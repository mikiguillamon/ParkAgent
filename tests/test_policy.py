"""Contrasts of independently pinned documentary editions on disposable review ledgers."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.app import evidence
from services.ingestion.fetch import ROOT, digest, version
from services.review import policy
from services.review.store import Ledger


def book(release="r1"):
    return {
        "municipality": "BCN",
        "version": release,
        "reviewed": "2026-12-10",
        "review_before": "2027-01-01",
        "sources": {
            name: {
                "name": name,
                "reference": "2026-12-0" + str(i),
                "reference_kind": "Publicación",
                "status": "active",
                "license": "synthetic",
                "effective_at": None,
                "url": "https://example.invalid/" + name,
            }
            for i, name in enumerate(("law", "op"), start=1)
        },
        "claims": {"hours": {"source": "law", "requires": ["law"], "action": "ticket"}},
        "conflicts": {
            "ticket": {
                "left": {"source": "law", "id": "art1", "value": "always"},
                "right": {"source": "op", "id": "faq3", "value": "never"},
                "title": "Tique",
            }
        },
    }


class PolicyTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = datetime(2026, 12, 17, 22, 59, tzinfo=UTC)
        self.ledger = Ledger(Path(tmp.name) / "simulation.sqlite3", clock=lambda: self.now)
        self.addCleanup(self.ledger.close)
        self.key = "BCN:NORM-ticket:norm_conflict"

    def review(self, edition):
        raw = json.dumps(edition).encode()
        with patch.object(evidence, "PIN", digest(raw)):
            return policy.observe(self.ledger, raw)

    def test_current_normative_conflicts_use_explicit_comparability(self):
        first = policy.refresh(self.ledger)
        self.assertEqual(policy.refresh(self.ledger), first)
        cases = self.ledger.queue()
        self.assertGreaterEqual(sum(c["category"] == "norm_conflict" for c in cases), 7)
        row = self.ledger.detail("BCN:NORM-zbe-dias:norm_conflict")
        self.assertFalse(row["can_ask"])
        issue = row["history"][0]["issue"]
        self.assertIsNone(issue["newest_reference"])
        self.assertIn("10", issue["left"]["value"])
        self.assertIn("24", issue["right"]["value"])

    def test_two_week_notice_survives_daily_refresh_and_reopens_once_at_deadline(self):
        key = "BCN:NORM-MATRIX:norm_due"
        before = self.review(book())
        self.assertNotIn(key, {c["id"] for c in self.ledger.queue()})
        # 00:00 in Barcelona on 18 December, 14 days before 1 January.
        self.now += timedelta(minutes=1)
        warning = self.review(book())
        self.assertNotEqual(before, warning)
        case = self.ledger.detail(key)
        self.assertEqual((case["generation"], case["priority"]), (1, 0))
        self.assertFalse(case["can_ask"])
        self.assertIn("próxima", case["label"])
        first = case["history"][0]
        self.assertEqual(first["observed"], "2026-12-18")
        self.assertEqual(first["issue"]["left"]["record_id"], "r1")
        self.assertEqual(first["issue"]["right"]["record_id"], "review_before")
        self.assertIn("2027-01-01", first["issue"]["right"]["value"])
        self.assertIsNone(first["sources"]["matrix"]["effective_at"])
        self.assertIsNone(first["issue"]["newest_effective"])
        self.ledger.moderate(key, case["revision"], "take")
        self.ledger.moderate(key, self.ledger.detail(key)["revision"], "archive", "uncertain")
        archived = self.ledger.detail(key)
        for _ in range(13):
            self.now += timedelta(days=1)
            self.assertEqual(self.review(book()), warning)
            self.assertEqual(self.ledger.detail(key), archived)
        self.now += timedelta(days=1)
        expired = self.review(book())
        self.assertNotEqual(expired, warning)
        due = self.ledger.detail(key)
        self.assertEqual((due["state"], due["generation"]), ("open", 2))
        self.assertEqual(due["label"], "Revisión normativa vencida")
        self.assertEqual(due["history"][1], first)
        self.now += timedelta(days=1)
        self.assertEqual(self.review(book()), expired)
        self.assertEqual(self.ledger.detail(key), due)
        self.review(book("r2") | {"review_before": "2027-02-01"})
        self.assertFalse(self.ledger.detail(key)["present"])
        self.now = datetime(2027, 1, 17, 23, tzinfo=UTC)
        self.review(book("r2") | {"review_before": "2027-02-01"})
        renewed = self.ledger.detail(key)
        self.assertEqual((renewed["generation"], renewed["present"]), (3, True))
        self.assertEqual(renewed["history"][0]["issue"]["left"]["record_id"], "r2")

    def test_expiry_on_madrid_midnight_and_separate_street_snapshot(self):
        l = self.ledger
        self.now = datetime(2026, 12, 31, 22, 59, tzinfo=UTC)
        before = self.review(book())
        self.assertEqual(self.review(book()), before)
        self.assertIsNone(l.latest())
        self.assertEqual({c["category"] for c in l.queue()}, {"norm_conflict", "norm_due"})
        row = l.detail(self.key)
        self.assertFalse(row["can_ask"])
        issue = row["history"][0]["issue"]
        self.assertEqual(issue["left"]["record_id"], "art1")
        self.assertEqual(issue["right"]["record_id"], "faq3")
        self.assertEqual(issue["newest_reference"], "op")
        self.assertIsNone(issue["newest_effective"])
        l.moderate(self.key, row["revision"], "take")
        l.moderate(self.key, l.detail(self.key)["revision"], "archive", "uncertain")
        self.assertEqual(l.detail(self.key)["events"][0]["version"], before)
        l.sync(ROOT / "Data/derived/BCN" / version()[:12])
        self.assertTrue(l.detail(self.key)["present"])
        self.assertEqual(l.detail(self.key)["state"], "archived")
        self.now += timedelta(minutes=1)
        after = self.review(book())
        self.assertNotEqual(before, after)
        self.assertEqual(self.review(book()), after)
        self.assertEqual(len(l.operations()["imports"]), 1)
        self.assertEqual(l.latest()["version"], version())
        due = l.detail("BCN:NORM-MATRIX:norm_due")
        self.assertTrue(due["present"])
        self.assertEqual(due["priority"], 0)
        self.assertEqual(l.detail(self.key)["generation"], 1)
        self.review(book("r2") | {"review_before": "2027-02-01"})
        self.assertFalse(l.detail(due["id"])["present"])

    def test_corruption_recovery_duplicate_id_and_rollback(self):
        l = self.ledger
        raw = json.dumps(book()).encode()
        with patch.object(evidence, "PIN", digest(raw)):
            policy.observe(l, raw)
            bad = policy.observe(l, b"{")
            self.assertEqual(policy.observe(l, b"{"), bad)
            row = l.detail("BCN:NORM-MATRIX:norm_integrity")
            self.assertTrue(row["present"])
            self.assertTrue(l.detail(self.key)["present"])
            self.assertEqual(row["history"][0]["issue"]["right"]["value"], digest(b"{"))
            policy.observe(l, raw)
            self.assertFalse(l.detail(row["id"])["present"])
            policy.observe(l, None)
            self.assertEqual(l.detail(row["id"])["generation"], 2)
        with self.assertRaisesRegex(ValueError, "ya registrada"):
            self.review(book() | {"conflicts": {}})
        self.assertTrue(l.detail(self.key)["present"])
        self.assertEqual(l.db.execute("SELECT COUNT(*) FROM policy_editions").fetchone()[0], 1)

    def test_conflict_disappears_reappears_and_document_data_changes(self):
        l = self.ledger
        self.review(book())
        newer = book("r2")
        newer["sources"]["op"]["license"] = None
        newer["sources"]["law"]["retrieved_at"] = "2026-12-11"
        newer["conflicts"] = {}
        self.review(newer)
        self.assertFalse(l.detail(self.key)["present"])
        self.assertEqual(len(l.queue()), 2)
        change = l.detail("BCN:NORM-op:norm_change")["history"][0]["issue"]
        self.assertEqual(change["left"]["document"]["source"]["license"], "synthetic")
        self.assertIsNone(change["right"]["document"]["source"]["license"])
        changed = book("r3")
        changed["claims"]["hours"]["action"] = "check"
        self.review(changed)
        case = l.detail(self.key)
        self.assertEqual((case["state"], case["generation"]), ("open", 2))
        self.assertEqual(case["events"][0]["action"], "returned")
        issue = l.detail("BCN:NORM-law:norm_change")["history"][0]["issue"]
        self.assertEqual(issue["left"]["document"]["claims"]["hours"]["action"], "ticket")
        self.assertEqual(issue["right"]["document"]["claims"]["hours"]["action"], "check")
        removed = book("r4")
        removed["conflicts"] = {}
        del removed["sources"]["op"]
        self.review(removed)
        self.assertIsNone(
            l.detail("BCN:NORM-op:norm_change")["history"][0]["issue"]["right"]["value"]
        )
        self.review(book())
        self.assertEqual(l.detail(self.key)["generation"], 3)

"""Published hours are observations. Even the green hint must never imply a zero total."""

import json
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.app.planner import City
from services.ingestion.area import VH_EVIDENCE, read_vh
from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import catalog, operator_bytes
from services.review.community import Community
from services.review.store import Ledger
from tests import seed_clock

BASE = ROOT / "Data/derived/BCN" / version()[:12]


class TimingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        blank = Path(cls.enterClassContext(TemporaryDirectory()))
        with patch("services.ingestion.parking.operator_bytes", return_value=operator_bytes(blank)):
            cls.city = City(BASE)
            cls.parking = catalog()[1]
        cls.db = cls.enterClassContext(
            closing(Ledger(blank / "simulation.sqlite3", clock=seed_clock))
        )
        cls.db.sync(BASE, paired_parking=cls.parking)

    def quote(self, start, end, uid="19", *, detail=True, db=None, **changes):
        body = {
            "version": self.city.version,
            "parking_version": self.city.parking_version,
            "ids": uid,
            "start": start,
            "end": end,
            "badge": "C",
            "profile": "visitor",
            "authorized": False,
        }
        q = self.city.compare(db or self.db, body | changes, detail)[uid]
        timing = q["timing"]
        if detail:
            parts = timing["parts"]
            self.assertEqual(parts[0]["start"][:16], start)
            self.assertEqual(parts[-1]["end"][:16], end)
            self.assertEqual(sum(p["minutes"] for p in parts), q["minutes"])
            for i, part in enumerate(parts):
                duration = datetime.fromisoformat(part["end"]) - datetime.fromisoformat(
                    part["start"]
                )
                self.assertGreater(part["minutes"], 0)
                self.assertEqual(duration.total_seconds(), part["minutes"] * 60)
                if i:
                    self.assertEqual(parts[i - 1]["end"], part["start"])
        else:
            self.assertNotIn("parts", timing)
            self.assertNotIn("free_source", timing)
        return q

    def test_limit_is_not_a_curfew_and_end_is_exclusive(self):
        start = "2026-12-14T10:00"
        q = self.quote(start, "2026-12-14T11:00", "7")
        self.assertEqual(q["cents"], 325)
        self.assertIsNone(q["timing"]["first"])
        q = self.quote(start, "2026-12-14T11:01", "7")
        self.assertIsNone(q["cents"])
        self.assertEqual(q["reason"], "overLimit")
        self.assertEqual(q["timing"]["state"], "inside")
        self.assertEqual(q["timing"]["first"], {"at": "2026-12-14T11:00:00+01:00", "kind": "limit"})
        self.assertEqual(
            [(i["state"], i["minutes"]) for i in q["timing"]["parts"]],
            [("inside", 60), ("limit", 1)],
        )

    def test_evening_and_overnight_changes_have_no_price(self):
        q = self.quote("2026-12-14T19:30", "2026-12-15T08:30")
        self.assertIsNone(q["cents"])
        self.assertEqual(q["timing"]["first"], {"at": "2026-12-14T20:00:00+01:00", "kind": "end"})
        self.assertEqual(q["timing"]["state"], "mixed")
        self.assertEqual(
            [(i["state"], i["minutes"]) for i in q["timing"]["parts"]],
            [("inside", 30), ("outside", 720), ("inside", 30)],
        )
        self.assertFalse(q["timing"]["free_hint"])
        early = self.quote("2026-12-14T07:30", "2026-12-14T10:30")
        self.assertEqual(early["timing"]["first"]["kind"], "start")
        self.assertEqual(
            [i["state"] for i in early["timing"]["parts"]], ["outside", "inside", "limit"]
        )

    def test_sunday_is_only_a_hint_outside_both_hours(self):
        start, end = "2026-12-13T10:00", "2026-12-13T11:00"
        q = self.quote(start, end)
        self.assertEqual(q["state"], "outside")
        self.assertTrue(q["timing"]["free_hint"])
        self.assertTrue(q["timing"]["free_source"]["url"].endswith("area-verde"))
        self.assertIsNone(q["cents"])
        self.assertEqual(q["group"], "check")
        self.assertTrue(self.quote(start, end, detail=False)["timing"]["free_hint"])
        self.assertFalse(self.quote(start, end, profile="delivery")["timing"]["free_hint"])
        for uid in ("7", "4934", "8507", "8999", "19050", "6602", "8"):
            self.assertFalse(self.quote(start, end, uid)["timing"]["free_hint"])
        self.assertEqual(self.quote(start, end, "4934")["cents"], 300)
        self.assertFalse(self.quote("2026-12-12T10:00", "2026-12-12T11:00")["timing"]["free_hint"])
        self.assertFalse(self.quote("2026-12-14T21:59", "2026-12-15T08:00")["timing"]["free_hint"])
        self.assertTrue(self.quote("2026-12-14T22:00", "2026-12-15T08:00")["timing"]["free_hint"])

    def test_split_dum_cannot_imply_free_or_unauthorized_access(self):
        start, end = "2026-12-14T10:00", "2026-12-14T16:00"
        q = self.quote(start, end, "8507")
        self.assertEqual(q["group"], "excluded")
        self.assertEqual([p["minutes"] for p in q["timing"]["parts"]], [60, 240, 60])
        self.assertFalse(q["timing"]["free_hint"])
        goods = self.quote(start, end, "8507", profile="delivery", authorized=True)
        # Literal windows are identical. Eligibility and actions depend on the driver.
        for key in ("first", "state", "free_hint"):
            self.assertEqual(goods["timing"][key], q["timing"][key])
        for a, b in zip(goods["timing"]["parts"], q["timing"]["parts"], strict=True):
            for key in ("start", "end", "minutes", "state"):
                self.assertEqual(a[key], b[key])
        self.assertEqual(goods["timing"]["parts"][0]["reason"], "loadingLimit")
        self.assertEqual(q["timing"]["parts"][0]["reason"], "loadingOnly")
        self.assertIsNone(goods["cents"])
        conflict = self.quote("2026-12-12T10:00", "2026-12-12T11:00", "8999")
        self.assertEqual(conflict["state"], "conflict")
        self.assertEqual(conflict["timing"]["state"], "unknown")
        self.assertIsNone(conflict["timing"]["first"])

    def test_calendar_boundaries_and_true_elapsed_duration(self):
        for day in ("2026-12-25", "2028-01-02"):
            q = self.quote(day + "T10:00", day + "T11:00")
            self.assertEqual(q["timing"]["state"], "unknown")
            self.assertFalse(q["timing"]["free_hint"])
        beach = self.quote("2026-12-25T10:00", "2026-12-25T11:00", "4934")
        self.assertEqual(beach["timing"]["state"], "inside")
        for day, expected in (("2026-03-29", 60), ("2026-10-25", 180)):
            q = self.quote(day + "T01:30", day + "T03:30")
            self.assertEqual(q["timing"]["parts"][0]["minutes"], expected)
        midnight = self.quote("2026-12-24T22:00", "2026-12-25T00:00")
        self.assertEqual(midnight["timing"]["state"], "outside")

    def test_active_alert_suspends_even_a_hint(self):
        with (
            TemporaryDirectory() as work,
            closing(Ledger(Path(work) / "simulation.sqlite3", clock=seed_clock)) as db,
        ):
            db.sync(BASE, paired_parking=self.parking)
            token = Community(db).report(
                "user", {"kind": "temporary", "side": "even", "stationary": True, "segment": "19"}
            )
            window = ("2026-12-13T10:00", "2026-12-13T11:00")
            q = self.quote(*window, db=db)
            self.assertEqual(q["timing"]["state"], "unknown")
            self.assertFalse(q["timing"]["free_hint"])
            Community(db).withdraw("user", token)
            self.assertTrue(self.quote(*window, db=db)["timing"]["free_hint"])

    def test_vh_archive_and_next_cut_preserve_identity_and_uncertainty(self):
        key = "BCN:6602:hours_vh"
        with TemporaryDirectory() as work, closing(Ledger(Path(work) / "simulation.sqlite3")) as db:
            db.sync(BASE, paired_parking=self.parking)
            history = db.detail(key)["history"][0]
            issue = history["issue"]
            self.assertEqual(issue["left"]["record_id"], "13")
            self.assertIn("20:00", issue["left"]["value"])
            self.assertEqual(issue["right"]["record_id"], "VH/20250521")
            self.assertIn("22:00", issue["right"]["value"])
            self.assertEqual(issue["newest_reference"], "B02")
            self.assertIsNone(issue["newest_effective"])
            self.assertEqual(history["sources"]["AREA-VH"]["reference"], "2025-05-21")
            db.moderate(key, db.detail(key)["revision"], "take")
            db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
            evening = self.quote("2026-12-14T20:00", "2026-12-14T22:00", "6602", db=db)
            self.assertIsNone(evening["cents"])
            self.assertEqual(evening["state"], "conflict")
            self.assertEqual(evening["timing"]["state"], "unknown")
            self.assertEqual(evening["timing"]["vh_source"]["effective_at"], "2025-06-02")
            self.assertFalse(evening["timing"]["free_hint"])
            for name in ("tramos.geojson", "discrepancias.json", "metricas.json"):
                doc = json.loads((BASE / name).read_bytes())
                doc["version"] = "next"
                if "sources" in doc:
                    doc["sources"]["B08"]["retrieved_at"] = "2026-12-14T16:00:00+00:00"
                (Path(work) / name).write_text(json.dumps(doc))
            db.sync(Path(work))
            case = db.detail(key)
            self.assertEqual(
                (case["state"], case["generation"], len(case["history"])), ("archived", 1, 2)
            )
            self.assertIn(key, db.holds("6602", "next"))
            altered = Path(work) / "changed.json"
            altered.write_bytes(VH_EVIDENCE.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "VH"):
                read_vh(altered)

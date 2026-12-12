"""Independent fixtures from the cited articles, calendars and notices for Barcelona."""

import json
from contextlib import closing
from copy import deepcopy
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from urllib.parse import urlsplit

from services.app import evidence
from services.app.assessment import access_notice
from services.app.planner import local_time
from services.ingestion.area import PUBLIC
from services.review import policy
from services.review.store import Ledger
from services.rules.model import Profile

REVIEW = date(2026, 12, 12)


def unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("Repeated identifier in documentary evidence")
    return row


class DocumentaryEvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = json.loads(evidence.MATRIX.read_bytes(), object_pairs_hook=unique)
        cls.sources = cls.book["sources"]
        cls.claims = cls.book["claims"]

    def test_links_scope_and_review_are_auditable_and_never_approve_permission(self):
        self.assertEqual(self.book, evidence.current(today=REVIEW))
        self.assertEqual(self.book["municipality"], "BCN")
        self.assertFalse(self.book["scope_confirmed"])
        self.assertLess(REVIEW, date.fromisoformat(self.book["review_before"]))
        for key, source in self.sources.items():
            with self.subTest(source=key):
                for field in ("issuer", "name", "id", "license", "attribution", "reference_kind"):
                    self.assertTrue(source[field].strip())
                for field in ("url", "terms"):
                    link = urlsplit(source[field])
                    self.assertEqual(link.scheme, "https")
                    self.assertTrue(link.hostname)
                    self.assertIsNone(link.username)
                self.assertLessEqual(date.fromisoformat(source["reference"]), REVIEW)
                self.assertLessEqual(date.fromisoformat(source["retrieved_at"][:10]), REVIEW)
                if source["sha256"] is not None:
                    self.assertRegex(source["sha256"], "^[a-f0-9]{64}$")
        for key, claim in self.claims.items():
            with self.subTest(claim=key):
                self.assertIn(claim["source"], claim["requires"])
                self.assertLessEqual(set(claim["requires"]), self.sources.keys())
                self.assertEqual(claim["review"], "documentary_only")
                self.assertNotIn(claim["result"], {"compatible_known_rules", "free", "approved"})
                for field in (
                    "profile",
                    "activity",
                    "residency",
                    "locator",
                    "physical_scope",
                    "exceptions",
                    "needed",
                    "pending",
                    "zones",
                    "phase",
                    "es",
                    "ca",
                ):
                    self.assertTrue(claim[field])
                self.assertEqual(claim["municipality"], "BCN")
                self.assertNotEqual(claim["es"], claim["ca"])
                (item,) = evidence.explain(self.book, [key, key])
                self.assertEqual(item["url"], self.sources[claim["source"]]["url"])
                self.assertEqual(item["id"], key)

    def test_fiscal_conditions_from_cve_202610021075(self):
        of = self.sources["OF312"]
        self.assertEqual(of["id"], "CVE 202610021075")
        self.assertEqual(of["approved"], "2026-01-30")
        self.assertEqual(of["effective_at"], "2026-02-02")
        self.assertEqual(of["sha256"], PUBLIC["sources"]["OF312"]["sha256"])
        # Art. 2.2, annex B, D and G. DUM and AREA outside regulation are separate bases.
        rows = self.claims
        self.assertEqual(rows["short_fee"]["conditions"]["taxable_over_minutes"], 2)
        self.assertEqual(rows["rounding"]["conditions"], {"mode": "floor", "step_cents": 5})
        self.assertEqual(
            rows["resident_fee"]["conditions"],
            {"cents_per_day_or_fraction": 20, "weekly_cap_cents": 100, "max_calendar_days": 7},
        )
        self.assertEqual(rows["resident_out"]["result"], "ordinary")
        self.assertEqual(rows["dum_fee"]["conditions"]["cents"], 0)
        self.assertEqual(rows["dum_fee"]["action"], "validate")
        self.assertTrue(rows["dum_fee"]["conditions"]["validation_required"])
        self.assertEqual(rows["dum_fee"]["activity"], "loading")
        self.assertEqual(
            rows["dum_guild"]["conditions"]["windows"], [["08:00", "10:00"], ["14:00", "20:00"]]
        )
        self.assertEqual(rows["dum_special"]["conditions"]["max_permits_per_month"], 6)
        self.assertEqual(rows["dum_special"]["conditions"]["max_minutes"], 360)
        self.assertTrue(rows["dum_limit"]["conditions"]["signed_limit_required"])
        self.assertEqual(rows["dum_limit"]["conditions"]["extra_minutes_dgt_zero"], 30)
        self.assertEqual(rows["dum_sessions"]["action"], "move")
        self.assertEqual(rows["sessions"]["result"], "unknown")
        self.assertEqual(rows["outside_fee"]["conditions"]["cents"], 0)
        self.assertFalse(rows["outside_fee"]["conditions"]["proves_permission"])
        self.assertEqual(rows["ticket"]["action"], "ticket")
        self.assertEqual(rows["zero_badge"]["action"], "ticket")
        self.assertEqual(
            rows["episode"]["conditions"]["extra_cents_per_hour"],
            {"0": 0, "ECO": 0, "C": 200, "B": 200, "none": 200},
        )
        for key in ("azl_out", "vm_out", "exclusive_out", "dum_out", "uncovered", "pmr_dum"):
            self.assertNotEqual(rows[key]["result"], "conditional_zero")

    def test_calendar_boundaries_and_withdrawal_of_supporting_sources(self):
        def available(claim, when, edition=None):
            return evidence.available(edition or self.book, [claim], date.fromisoformat(when))

        self.assertFalse(available("price", "2026-02-01"))
        self.assertTrue(available("price", "2026-02-02"))
        self.assertFalse(available("beach", "2026-03-31"))
        self.assertTrue(available("beach", "2026-04-01"))
        self.assertTrue(available("beach", "2026-09-30"))
        self.assertFalse(available("litoral", "2026-09-30"))
        self.assertFalse(available("beach", "2026-10-01"))
        self.assertTrue(available("litoral", "2026-10-01"))
        self.assertTrue(available("litoral", "2026-12-31"))
        self.assertFalse(available("litoral", "2027-01-01"))
        for key in ("litoral", "vm_out", "azl_out", "ticket", "dum_in", "dum_sessions", "zbe"):
            self.assertTrue(available(key, "2026-12-12"))
            for source in self.claims[key]["requires"]:
                with self.subTest(claim=key, source=source):
                    changed = deepcopy(self.book)
                    changed["sources"][source]["license"] = ""
                    self.assertFalse(available(key, "2026-12-12", changed))
                    changed["sources"].pop(source)
                    self.assertFalse(available(key, "2026-12-12", changed))

    def test_outside_meter_billing_ticket_and_permission_are_independent(self):
        faq = self.sources["SMOU-FAQ"]
        self.assertEqual(faq["url"], "https://www.smou.cat/es/faqs/parquimetro")
        for source in ("SMOU-FAQ", "AREA-AZL", "AREA-VM", "AREA-NONRES"):
            self.assertEqual(set(self.sources[source]["languages"]), {"ca", "en"})
            for url in self.sources[source]["languages"].values():
                self.assertEqual(urlsplit(url).scheme, "https")
        for key in ("meter_out", "meter_limit", "meter_reserve", "outside_ticket"):
            row = self.claims[key]
            self.assertEqual(row["zones"], ["AZL", "VM"])
            self.assertEqual(row["residency"], "ordinary_rate")
            self.assertTrue(evidence.available(self.book, [key], REVIEW))
            changed = deepcopy(self.book)
            changed["sources"]["SMOU-FAQ"]["status"] = "reference"
            self.assertFalse(evidence.available(changed, [key], REVIEW))
            # The tax ordinance remains available even if a service FAQ is withdrawn.
            self.assertTrue(evidence.available(changed, ["outside_fee"], REVIEW))
        advance = self.claims["meter_out"]["conditions"]
        self.assertTrue(advance["advance_start_supported"])
        self.assertTrue(advance["requires_acceptance"])
        self.assertEqual(advance["charge_starts"], "paid_window_open")
        self.assertFalse(advance["proves_permission"])
        self.assertFalse(
            self.claims["meter_reserve"]["conditions"]["preauthorization_is_final_charge"]
        )
        self.assertEqual(self.claims["outside_ticket"]["result"], "unknown")
        self.assertEqual(self.claims["meter_receipt"]["action"], "ticket")
        self.assertEqual(self.claims["meter_limit"]["action"], "move")
        limit = self.claims["meter_limit"]["conditions"]
        self.assertFalse(limit["extension_beyond_limit"])
        self.assertIsNone(limit["reset_after_break"])

    def test_guides_are_zone_specific_and_cannot_fill_missing_signs(self):
        blue, green = self.claims["azl_out"], self.claims["vm_out"]
        self.assertEqual((blue["dimension"], blue["result"]), ("fee", "conditional"))
        self.assertEqual((green["dimension"], green["result"]), ("use", "hint"))
        for row in (blue, green):
            self.assertFalse(row["conditions"]["proves_permission"])
            self.assertTrue(row["conditions"]["alternate_use_must_be_checked"])
        usual = self.claims["azl_schedule"]["conditions"]
        self.assertEqual(usual["usual_windows"], [["09:00", "20:00"]])
        for day in ("saturday", "sunday", "holidays"):
            self.assertEqual(usual[day], "possible")
        self.assertEqual(
            self.claims["vm_schedule"]["conditions"]["possible_windows"],
            [["08:00", "20:00"], ["08:00", "22:00"]],
        )
        self.assertEqual(
            self.claims["vm_resident_schedule"]["conditions"]["usual_windows"],
            [["08:00", "20:00"]],
        )
        for key in ("azl_schedule", "vm_schedule", "vm_resident_schedule"):
            self.assertTrue(self.claims[key]["conditions"]["signed_hours_required"])
        self.assertFalse(evidence.available(self.book, ["sign_examples"], REVIEW))
        self.assertEqual(self.claims["parking_marks"]["result"], "unknown")

    def test_rgc_change_of_municipal_powers_reference_in_october(self):
        before, after = date(2026, 9, 30), date(2026, 10, 1)
        self.assertEqual(self.sources["RD518"]["id"], "BOE-A-2026-13889")
        self.assertTrue(evidence.available(self.book, ["municipal_legacy"], before))
        self.assertFalse(evidence.available(self.book, ["municipal_legacy"], after))
        self.assertFalse(evidence.available(self.book, ["municipal"], before))
        self.assertTrue(evidence.available(self.book, ["municipal"], after))
        self.assertIn("156", self.claims["municipal"]["locator"])

    def test_annual_calendar_labels_and_local_exceptions(self):
        calendar = self.sources["FEST"]["calendar"]
        self.assertEqual(calendar["2026"]["local"], ["05-25", "09-24"])
        self.assertEqual(calendar["2027"]["local"], ["05-17", "09-24"])
        self.assertIn("12-26", calendar["2026"]["catalonia"])
        self.assertNotIn("12-26", calendar["2027"]["catalonia"])
        self.assertIn("12-25", calendar["2026"]["state"])
        for year in ("2026", "2027"):
            days = [d for scope in calendar[year].values() for d in scope]
            self.assertEqual(len(set(days)), 14)
            self.assertCountEqual(days, PUBLIC["holidays"][year])
        self.assertEqual(self.claims["holiday"]["result"], "unknown")
        self.assertEqual(self.claims["beach"]["window"]["before"], "2026-10-01")
        self.assertEqual(self.claims["litoral"]["window"]["from"], "2026-10-01")
        self.assertTrue(self.claims["litoral"]["window"]["holidays"])
        self.assertEqual(self.claims["vh"]["window"]["end"], "22:00")
        self.assertEqual(self.claims["vh"]["window"]["weekdays"], [1, 2, 3, 4, 5])
        self.assertFalse(evidence.available(self.book, ["app_start"], REVIEW))
        self.assertFalse(evidence.available(self.book, ["exclusive_dum"], REVIEW))

    def test_original_disagreements_reach_local_review_with_both_values(self):
        now = datetime(2026, 12, 12, 12, tzinfo=UTC)
        with (
            TemporaryDirectory() as work,
            closing(Ledger(Path(work) / "simulation.sqlite3", clock=lambda: now)) as db,
        ):
            policy.refresh(db)
            policy.refresh(db)
            for key, conflict in self.book["conflicts"].items():
                with self.subTest(key=key):
                    case = db.detail(f"BCN:NORM-{key}:norm_conflict")
                    self.assertFalse(case["can_ask"])
                    (snapshot,) = case["history"]
                    issue = snapshot["issue"]
                    self.assertEqual(issue["status"], "pending_review")
                    self.assertEqual(issue["newest_reference"], conflict["newest_reference"])
                    for side in ("left", "right"):
                        expected = conflict[side]
                        self.assertEqual(issue[side]["source"], expected["source"])
                        self.assertEqual(issue[side]["record_id"], expected["id"])
                        self.assertEqual(issue[side]["value"], expected["value"])
                        self.assertTrue(snapshot["sources"][expected["source"]]["reference_kind"])
            self.assertIsNone(self.book["conflicts"]["zbe-dias"]["newest_reference"])
            self.assertEqual(self.book["conflicts"]["pmr-dum"]["newest_reference"], "OCVV-MOD")

    def test_zbe_warns_about_driving_instants_without_granting_access(self):
        def notice(start, end, badge="none", day="2026-12-14"):
            return access_notice(
                Profile("car", badge),
                local_time(day + "T" + start),
                local_time(day + "T" + end),
                self.book,
            )

        self.assertIsNone(notice("06:00", "06:59"))
        start = notice("06:59", "07:00")
        self.assertEqual(start["check_at"], ["2026-12-14T07:00:00+01:00"])
        self.assertEqual(start["id"], "zbe")
        self.assertFalse(start["route_confirmed"])
        self.assertEqual(notice("20:00", "20:01")["check_at"], ["2026-12-14T20:00:00+01:00"])
        self.assertIsNone(notice("20:01", "20:02"))
        self.assertIsNone(notice("08:00", "09:00", day="2026-09-24"))
        self.assertIsNone(notice("08:00", "09:00", day="2026-12-25"))
        self.assertIsNone(notice("08:00", "09:00", day="2026-12-12"))
        self.assertEqual(notice("08:00", "09:00", "B")["id"], "zbe_b")
        self.assertIsNone(notice("08:00", "09:00", "C"))

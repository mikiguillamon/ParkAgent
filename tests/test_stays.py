"""Checks from Barcelona OF 3.12 and the literal schedules, not planner snapshots."""

from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.app import evidence
from services.app.planner import City, local_time, params
from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import catalog, operator_bytes
from services.review.store import Ledger
from services.rules.engine import evaluate, first_window
from services.rules.model import Profile, Rule, Segment, Use, Window
from tests import seed_clock
from tests.synthetic_stays import BEGIN, CHANGE, END, RULES

BASE = ROOT / "Data/derived/BCN" / version()[:12]
DELIVERY = {"profile": "delivery", "authorized": True, "loading": True}
CAR = Profile("car", "C")


class DecisionTests(TestCase):
    def test_explicit_free_and_zero_with_ticket_are_distinct(self):
        for uid, (_, rules) in RULES.items():
            segment = Segment(uid, "v", rules, scope_confirmed=True, reviewed=True)
            result = evaluate(segment, CAR, BEGIN, CHANGE)
            self.assertEqual(result.estimated_cost_cents, 0)
            if uid == "99999001":
                self.assertTrue(result.free_verified)
                self.assertIsNone(result.first_action_at)
                after = evaluate(segment, CAR, BEGIN, CHANGE + timedelta(minutes=1))
                self.assertFalse(after.free_verified)
                self.assertIsNone(after.estimated_cost_cents)
                self.assertEqual(after.known_cents, 0)
                self.assertEqual(after.first_action, "move")
                self.assertEqual(after.first_action_at, CHANGE)
                self.assertEqual(after.status, "prohibited")
            else:
                self.assertFalse(result.free_verified)
                self.assertEqual(result.first_action, "obtain_ticket")
            for changed in (
                replace(segment, review_holds=("pending",)),
                replace(segment, scope_confirmed=False),
                replace(segment, covered=False),
                replace(segment, reviewed=False),
                replace(segment, rules=(replace(rules[0], available=False),)),
            ):
                check = evaluate(changed, CAR, BEGIN, CHANGE)
                self.assertFalse(check.free_verified)
                self.assertIsNone(check.estimated_cost_cents)

    def test_first_actionable_window_after_temporary_ban_and_gap(self):
        free = Rule("a", Use.FREE, BEGIN, END)
        ban = Rule(
            "b", Use.TEMPORARY_BAN, BEGIN + timedelta(minutes=14), BEGIN + timedelta(minutes=20)
        )
        segment = Segment("x", "v", (free, ban), scope_confirmed=True, reviewed=True)
        self.assertIsNone(first_window(segment, CAR, BEGIN, 15, horizon_minutes=34))
        plan = first_window(segment, CAR, BEGIN, 15, horizon_minutes=35)
        self.assertTrue(plan.free_verified)
        self.assertEqual(plan.intervals[0].start, BEGIN + timedelta(minutes=20))
        self.assertIsNone(
            first_window(
                replace(segment, rules=(replace(free, limit_minutes=14),)),
                CAR,
                BEGIN,
                15,
                horizon_minutes=40,
            )
        )
        short = Rule(
            "c",
            Use.PAID,
            BEGIN,
            END,
            (Window(1320, 1321), Window(1322, 1323)),
            hourly_cents=(("C", 100),),
        )
        gap = Rule("d", Use.FREE, BEGIN, END, (Window(1321, 1322),))
        result = evaluate(
            replace(segment, rules=(short, gap)), CAR, BEGIN, BEGIN + timedelta(minutes=3)
        )
        self.assertEqual([p.cents for p in result.intervals], [2, 0, 2])
        self.assertEqual(result.estimated_cost_cents, 4)


class BarcelonaTests(TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(cls.enterClassContext(TemporaryDirectory()))
        cls.db = cls.enterClassContext(
            closing(Ledger(path / "simulation.sqlite3", clock=seed_clock))
        )
        with patch("services.ingestion.parking.operator_bytes", return_value=operator_bytes(path)):
            cls.city = City(BASE)
            cls.db.sync(BASE, paired_parking=catalog()[1])

    def quote(self, uid="19", a="14T10:00", b="14T11:00", **changes):
        body = {
            "profile": "visitor",
            "badge": "C",
            "authorized": False,
            "ids": uid,
            "version": self.city.version,
            "parking_version": self.city.parking_version,
            "start": "2026-12-" + a,
            "end": "2026-12-" + b,
        } | changes
        summary = self.city.compare(self.db, body)[uid]
        q = self.city.compare(self.db, body, True)[uid]
        for k in (
            "use",
            "first_action",
            "cost_state",
            "known_cents",
            "fee_cents",
            "cents",
            "condition",
            "group",
        ):
            self.assertEqual(q[k], summary[k])
        for k in ("area_free_until", "area_check"):
            self.assertEqual(q.get(k), summary.get(k))
        self.assertFalse(q["free_verified"])
        self.assertEqual((q["occupancy"], q["access"]), ("unknown", "unknown"))
        if "timing" in q:
            ids = {r["id"] for r in q["evidence"]}
            cursor = local_time(body["start"]).astimezone(UTC)
            for part in q["timing"]["parts"]:
                self.assertEqual(datetime.fromisoformat(part["start"]), cursor)
                self.assertGreater(part["minutes"], 0)
                cursor += timedelta(minutes=part["minutes"])
                self.assertEqual(datetime.fromisoformat(part["end"]), cursor)
                self.assertLessEqual(set(part["evidence"]), ids)
            self.assertEqual(local_time(body["end"]).astimezone(UTC), cursor)
            self.assertEqual(q, self.city.stay(self.db, body | {"segment": uid})["plan"])
        return q

    def test_area_free_ends_at_the_next_meter_start_by_segment(self):
        for uid, start, end, opening in (
            ("19", "14T20:00", "15T08:00", "15T08:00"),
            ("19", "12T10:00", "12T11:00", "14T08:00"),
            ("3687", "12T10:00", "12T11:00", "14T09:00"),
            ("100", "14T20:00", "15T08:00", "15T08:00"),
            ("7", "14T20:00", "15T08:01", "15T09:00"),
            ("7", "14T20:00", "15T09:00", "15T09:00"),
            ("13", "12T20:00", "14T09:00", "14T09:00"),
            ("14", "13T10:00", "13T11:00", "14T09:00"),
            ("4578", "12T14:00", "12T14:01", "14T09:00"),
            ("4934", "24T20:00", "25T09:00", "25T09:00"),
        ):
            with self.subTest(uid=uid, start=start, end=end):
                q = self.quote(uid, start, end)
                until = "2026-12-" + opening + ":00+01:00"
                self.assertEqual(q["area_free_until"], until)
                self.assertEqual(q["horizon"], {"until": until, "kind": "start"})
                self.assertEqual(q["timing"]["parts"][0]["area_free_until"], until)
                self.assertEqual((q["fee_kind"], q["fee_cents"]), ("outside", 0))
                self.assertIsNone(q["cents"])
                self.assertIsNone(q["first_action"])
                self.assertEqual(q["use"], "unknown")
                refs = {e["id"]: e for e in q["evidence"]}
                self.assertEqual(refs["meter_out"]["source"], "SMOU-FAQ")
                self.assertEqual(refs["area_hours"]["source"], "B02")
                if uid in ("3687", "19"):
                    self.assertEqual(refs["area_map"]["url"], "https://areaverda.cat/es/plano")
                if uid == "100":
                    self.assertIn("B04/1723762", refs)
                if uid == "7":
                    self.assertTrue(q["nearby_reservation"])

    def test_area_free_never_covers_a_mixed_stay_or_guesses_other_uses(self):
        for uid, hour in (("19", "08"), ("7", "09")):
            with self.subTest(uid=uid):
                q = self.quote(uid, "14T19:30", f"15T{hour}:01")
                self.assertNotIn("area_free_until", q)
                parts = q["timing"]["parts"]
                self.assertEqual(
                    [p.get("area_free_until") for p in parts],
                    [None, f"2026-12-15T{hour}:00:00+01:00", None],
                )
                plus = self.quote(uid, "14T20:00", f"15T{hour}:01")
                self.assertNotIn("area_free_until", plus)
                self.assertEqual(plus["first_action"]["at"], parts[1]["area_free_until"])
        for uid in (
            "555",
            "5272",
            "11028",
            "8",
            "22",
            "8707",
            "8507",
            "8999",
            "967",
            "13475",
            "19050",
            "6602",
            "11507",
            "L-111323",
            "P-93308083222",
        ):
            with self.subTest(uid=uid):
                self.assertNotIn("area_free_until", self.quote(uid, "14T22:00", "15T07:59"))
        for uid, a, b in (
            ("13", "12T10:00", "12T11:00"),
            ("4578", "12T13:59", "12T14:01"),
            ("4934", "13T10:00", "13T11:00"),
            ("19", "25T10:00", "25T11:00"),
            ("19", "24T22:00", "25T08:00"),
            ("19", "31T22:00", "31T23:00"),
        ):
            self.assertNotIn("area_free_until", self.quote(uid, a, b))
        for options in (DELIVERY, DELIVERY | {"deliveryCar": "yes"}, {"residence": "local"}):
            self.assertNotIn("area_free_until", self.quote("19", "14T22:00", "15T07:00", **options))

    def test_area_free_holds_on_missing_or_changed_sources_and_unresolved_panels(self):
        def night(uid="19"):
            return self.quote(uid, "14T22:00", "15T07:00")

        for uid in ("4621", "5087", "18040", "196", "84"):
            q = night(uid)
            self.assertEqual(q["area_check"], "sign")
            self.assertNotIn("area_free_until", q)
            self.assertFalse(q["timing"]["free_hint"])
            self.assertIsNone(q["horizon"])
            self.assertIsNone(q["next_window"])
            self.assertIn("B04", {item["source"] for item in q["evidence"]})
        with patch.dict(self.city.evidence, {"19": {}}):
            self.assertEqual(night()["area_check"], "inventory")
            self.assertNotIn("area_free_until", night())
        with patch.dict(self.city.sources["B01"], {"csv_sha256": "0" * 64}):
            self.assertNotIn("area_free_until", night())
        with patch("services.ingestion.curbs.SIGN_SHA", "0" * 64):
            self.assertNotIn("area_free_until", night())
            self.assertEqual(night("7")["area_check"], "inventory")
        with patch.dict(self.city.sources["B07"], {"retrieved_at": "2023-01-01T10:00:00+00:00"}):
            self.assertNotIn("area_free_until", night())
        for source in ("SMOU-FAQ", "AREA-AZL", "OF312", "FEST"):
            with self.subTest(source=source):
                book = deepcopy(evidence.current())
                book["sources"][source]["status"] = "withdrawn"
                with patch.object(evidence, "current", return_value=book):
                    self.assertNotIn("area_free_until", night("7"))

    def test_ali_bei_one_minute_later_and_ordinary_tax_only(self):
        start = "14T22:00"
        free = self.quote("19", start, "15T08:00")
        self.assertTrue(free["timing"]["free_hint"])
        self.assertEqual(free["horizon"], {"kind": "start", "until": "2026-12-15T08:00:00+01:00"})
        self.assertEqual((free["fee_cents"], free["cents"], free["first_action"]), (0, None, None))
        after = self.quote("19", start, "15T08:01")
        self.assertFalse(after["timing"]["free_hint"])
        self.assertEqual(
            after["first_action"],
            {"at": "2026-12-15T08:00:00+01:00", "kind": "ticket", "conditional": True},
        )
        self.assertEqual([p["minutes"] for p in after["timing"]["parts"]], [600, 1])
        self.assertIsNone(after["cents"])
        self.assertIsNone(after["fee_cents"])
        mixed = self.quote("19", start, "15T08:30")
        self.assertEqual(
            (mixed["known_cents"], mixed["fee_cents"], mixed["cents"]), (185, 185, None)
        )
        split = self.quote("19", "14T19:30", "15T08:30")
        self.assertEqual(
            (split["known_cents"], split["fee_cents"], split["cents"]), (185, None, None)
        )
        self.assertEqual(split["timing"]["parts"][-1]["reference_cents"], 185)
        prolonged = self.quote("19", "14T19:30", "15T09:31")
        self.assertEqual(prolonged["timing"]["parts"][-1]["state"], "limit")
        self.assertEqual(prolonged["timing"]["parts"][-1]["minutes"], 1)
        self.assertEqual(prolonged["deadline"]["at"], "2026-12-15T09:30:00+01:00")
        exact = self.quote("19", "14T19:30", "15T09:30")
        self.assertEqual(exact["deadline"], prolonged["deadline"])
        self.assertIsNone(self.quote("19", "14T19:30", "15T09:29")["deadline"])

    def test_hours_only_and_window_search(self):
        self.assertEqual(
            self.quote()["horizon"], {"kind": "estimateLimit", "until": "2026-12-14T12:00:00+01:00"}
        )
        self.assertEqual(
            self.quote("19", "14T19:00", "14T19:30")["horizon"],
            {"kind": "end", "until": "2026-12-14T20:00:00+01:00"},
        )
        blue = self.quote("7", "14T07:30", "14T08:30")
        self.assertEqual(blue["fee_cents"], 0)
        self.assertFalse(blue["timing"]["free_hint"])
        self.assertEqual(blue["next_window"]["start"], "2026-12-14T09:00:00+01:00")
        self.assertEqual(blue["next_window"]["cents"], 325)
        self.assertTrue({"price", "ticket", "maximum"} <= {r["id"] for r in blue["evidence"]})
        self.assertIsNone(self.quote("7", "14T07:30", "14T08:31")["next_window"])
        for uid in ("555", "5272", "11028"):
            q = self.quote(uid)
            self.assertEqual(q["condition"], "onlyInside")
            self.assertIsNone(q["fee_cents"])
            self.assertEqual(q["evidence"][0]["source"], "B04")
            self.assertEqual(self.quote(uid, "14T14:00", "14T15:00")["cents"], 325)
        self.assertEqual(self.quote("4934", "13T10:00", "13T11:00")["cents"], 300)
        self.assertEqual(self.quote("19050")["condition"], "season")
        self.assertEqual(self.quote("6602", "14T20:00", "14T22:00")["condition"], "vh")

    def test_loading_vehicle_activity_validation_limit_and_pauses(self):
        def dum(b="10:30", **kw):
            return self.quote("8707", "14T10:00", "14T" + b, **(DELIVERY | kw))

        allowed = dum()
        self.assertEqual(allowed["fee_cents"], 0)
        self.assertEqual(allowed["first_action"]["kind"], "validate")
        self.assertIsNone(allowed["cents"])
        self.assertEqual(dum("10:31")["deadline"]["at"], "2026-12-14T10:30:00+01:00")
        self.assertEqual(dum("10:31")["deadline"]["kind"], "move")
        self.assertEqual(
            dum("10:15")["horizon"], {"kind": "dumLimit", "until": "2026-12-14T10:30:00+01:00"}
        )
        self.assertEqual(dum("10:15", badge="0")["horizon"]["until"], "2026-12-14T11:00:00+01:00")
        close = self.quote("8707", "14T19:50", "14T20:05", **DELIVERY)
        self.assertEqual(close["timing"]["parts"][-1]["action"]["kind"], "check")
        opening = self.quote("8707", "14T07:50", "14T08:01")
        self.assertEqual(
            opening["first_action"],
            {"kind": "move", "at": "2026-12-14T08:00:00+01:00", "conditional": True},
        )
        for q, reason in (
            (dum("10:31"), "loadingLimit"),
            (dum(loading=False), "loadingActivity"),
            (dum(authorized=False), "loadingPermit"),
            (dum(deliveryCar="yes"), "loadingVehicle"),
            (dum("11:01", badge="0"), "loadingLimit"),
        ):
            self.assertEqual(q["condition"], reason)
            self.assertIsNone(q["fee_cents"])
            self.assertEqual(q["group"], "excluded")
        self.assertEqual(dum("11:00", badge="0")["fee_cents"], 0)
        self.assertEqual(
            self.quote("8507", "14T11:00", "14T15:00", **DELIVERY)["condition"], "onlyInside"
        )
        self.assertEqual(self.quote("8707", "14T22:00", "15T08:00")["condition"], "outside")
        self.assertEqual(self.quote("8507", "14T22:00", "15T08:00")["condition"], "onlyInside")
        self.assertEqual(self.quote("14074", "25T22:00", "26T08:00")["timing"]["state"], "inside")
        for uid in ("9418", "8999", "9884"):
            self.assertEqual(
                self.quote(uid, "12T10:00", "12T10:30", **DELIVERY)["condition"], "conflict"
            )

    def test_resident_and_nonresident(self):
        for duration in ("01", "02"):
            short = self.quote("19", "14T10:00", "14T10:" + duration, residence="local")
            self.assertIsNone(short["fee_cents"])
            self.assertIn("short_fee", short["timing"]["parts"][0]["evidence"])
        self.assertEqual(self.quote(b="14T10:03", residence="local")["fee_cents"], 20)
        self.assertEqual(self.quote(residence="other")["cents"], 375)
        local = self.quote(residence="local")
        self.assertEqual(
            (local["fee_cents"], local["cents"], local["use"]), (20, None, "conditional")
        )
        self.assertEqual(self.quote("7", residence="local")["cents"], 325)
        self.assertEqual(self.quote("22", residence="local")["fee_cents"], 20)
        self.assertEqual(self.quote("22", "14T22:00", "15T08:00")["group"], "excluded")
        self.assertEqual(self.quote("8", "14T22:00", "15T08:00")["condition"], "outside")
        self.assertEqual(self.quote("1044")["timing"]["state"], "unknown")
        weekend = self.quote("8", "18T22:00", "19T08:01")
        self.assertEqual(
            [(p["state"], p["minutes"]) for p in weekend["timing"]["parts"]],
            [("outside", 600), ("unknown", 1)],
        )
        self.assertEqual(
            self.quote("8", "18T22:00", "19T08:00")["horizon"],
            {"kind": "checked", "until": "2026-12-19T08:00:00+01:00"},
        )
        with self.assertRaises(ValueError):
            params(
                dict(
                    start="2026-12-12T10:00",
                    end="2026-12-12T10:30",
                    **DELIVERY,
                    badge="C",
                    loading_value=True,
                    residence="any",
                )
            )

    def test_bus_schedule_continues_on_holidays_and_never_grants_free_use(self):
        for uid, close in (("11507", "20:00"), ("18202", "15:00")):
            q = self.quote(uid, "25T07:59", "25T" + close)
            self.assertEqual(q["condition"], "bus")
            self.assertEqual(q["group"], "excluded")
            self.assertEqual(q["first_action"]["at"], "2026-12-25T08:00:00+01:00")
            self.assertTrue(q["first_action"]["conditional"])
            after = self.quote(uid, "25T" + close, "25T22:00")
            self.assertEqual(after["timing"]["state"], "outside")
            self.assertFalse(after["timing"]["free_hint"])
            self.assertIsNone(after["fee_cents"])

    def test_no_assumed_session_or_limit_after_an_unknown_holiday(self):
        for arrival in ("25T08:00", "25T19:30"):
            q = self.quote("19", arrival, "28T09:00")
            self.assertIsNone(q["known_cents"])
            self.assertIsNone(q["deadline"])
            last = q["timing"]["parts"][-1]
            self.assertEqual((last["state"], last["minutes"]), ("inside", 60))
            self.assertEqual(last["reference_cents"], 375)

    def test_overlapping_reservations_cannot_yield_even_a_tax_suggestion(self):
        for uid, record, a, b, profile in [
            ("11027", "122615", "14T07:00", "14T08:00", {}),
            ("967", "93923", "14T22:00", "15T08:00", {}),
            ("13475", "61479", "14T22:00", "15T08:00", {}),
            ("5444", "120210", "12T10:00", "12T11:00", {}),
            ("3780", "118073", "12T10:00", "12T11:00", {}),
            ("8935", "56256", "14T10:00", "14T10:30", DELIVERY),
        ]:
            with self.subTest(uid=uid):
                q = self.quote(uid, a, b, **profile)
                self.assertEqual(q["condition"], "conflict")
                self.assertIn(record, q["evidence"][0]["locator"])
                self.assertFalse(q["timing"]["free_hint"])
                for key in ("cents", "fee_cents", "horizon", "next_window"):
                    self.assertIsNone(q[key])
        self.assertIsNone(self.quote("8675", "14T22:00", "15T07:00")["horizon"])
        self.assertIn("pmr_plate", self.quote("13475")["timing"]["parts"][0]["evidence"])
        self.assertIn("taxi", self.quote("967")["timing"]["parts"][0]["evidence"])

    def test_beach_permissions_never_backdated_from_autumn(self):
        for uid in ("17713", "17714", "17716", "17717", "17718"):
            q = self.quote(uid, start="2026-09-06T10:00", end="2026-09-06T11:00")
            self.assertFalse(q["timing"]["free_hint"])
            self.assertIsNone(q["fee_cents"])
            self.assertIsNone(q["next_window"])
            self.assertTrue({"season", "beach"} <= {r["id"] for r in q["evidence"]})
            self.assertTrue(self.db.detail(f"BCN:{uid}:season_area")["present"])
        self.assertTrue(self.quote("17713", "13T10:00", "13T11:00")["timing"]["free_hint"])
        for source in ("AREA-AUTUMN", "BCN41187"):
            book = deepcopy(evidence.current())
            book["sources"][source]["status"] = "reference"
            with patch.object(evidence, "current", return_value=book):
                self.assertIsNone(self.quote("17713", "13T10:00", "13T11:00")["fee_cents"])
                self.assertIsNone(self.quote("4934", "13T10:00", "13T11:00")["cents"])

    def test_expiry_tampering_withdrawal_and_calendar_holes(self):
        self.assertIsNone(evidence.current(today=date(2027, 1, 1)))
        original = evidence.current()
        with TemporaryDirectory() as work:
            path = Path(work) / "policy.json"
            path.write_bytes(evidence.MATRIX.read_bytes())
            with patch.object(evidence, "MATRIX", path):
                self.assertEqual(self.quote()["cents"], 375)
                path.write_bytes(b"{}")
                self.assertIsNone(self.quote()["cents"])
                self.assertFalse(self.quote("19", "14T22:00", "15T08:00")["timing"]["free_hint"])
        for key, value in (("license", ""), ("status", "reference")):
            book = deepcopy(original)
            book["sources"]["OF312"][key] = value
            with patch.object(evidence, "current", return_value=book):
                self.assertEqual(self.quote()["condition"], "withdrawn")
        self.assertEqual(self.quote()["cents"], 375)
        self.assertEqual(self.quote("19", "24T19:30", "25T10:00")["known_cents"], 185)
        self.assertIsNone(self.quote(start="2026-12-31T23:00", end="2027-01-01T00:01")["fee_cents"])
        cross = self.quote(start="2026-12-31T19:00", end="2027-01-01T02:00", badge="none")
        self.assertEqual(cross["access_notice"]["check_at"], ["2026-12-31T19:00:00+01:00"])
        self.assertEqual(
            self.quote(start="2028-01-01T00:00", end="2028-01-01T00:01")["timing"]["state"],
            "unknown",
        )
        self.assertEqual(self.quote("19", "14T08:00", "21T08:00")["minutes"], 10080)
        with self.assertRaises(ValueError):
            self.quote("19", "14T08:00", "21T08:01")

    def test_unregulated_observations_do_not_enter_the_engine(self):
        self.assertEqual(len(self.city.lots), 843)
        lot = self.quote("L-111323", "14T20:00", "15T08:00")
        self.assertEqual((lot["lot"]["capacity"], lot["lot"]["hours"]), (23, "20-8h"))
        self.assertEqual(lot["use"], "unknown")
        self.assertIsNone(lot["cents"])
        self.assertNotIn("timing", lot)

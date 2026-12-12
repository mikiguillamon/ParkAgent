from dataclasses import replace
from datetime import UTC, date, timedelta
from unittest import TestCase

from hypothesis import given, settings
from hypothesis import strategies as st

from services.rules.demo import END, PROFILES, START, synthetic
from services.rules.engine import evaluate
from services.rules.model import (
    Calendar,
    Profile,
    Rule,
    Segment,
    Status,
    Use,
    Window,
    parse_local,
)


def at(value):
    return parse_local(value, "Europe/Madrid")


CAR = PROFILES["visitante"]
GOODS = PROFILES["reparto"]
MONDAY = at("2026-12-14T08:00+01:00")
MINUTE = timedelta(minutes=1)
FREE = Rule("free", Use.FREE, START, END)


def verified(*rules):
    return Segment("demo", "v1", rules, reviewed=True, scope_confirmed=True)


def check(segment, start=MONDAY, minutes=1, profile=CAR):
    return evaluate(segment, profile, start, start.astimezone(UTC) + minutes * MINUTE)


class EngineTests(TestCase):
    def test_change_mid_stay_and_exclusive_departure(self):
        arrival = at("2026-12-13T21:00+01:00")
        segment = synthetic("dum")
        self.assertEqual(evaluate(segment, CAR, arrival, MONDAY).status, Status.COMPATIBLE)
        result = evaluate(segment, CAR, arrival, MONDAY + MINUTE)
        self.assertEqual(result.status, Status.PROHIBITED)
        self.assertEqual(result.first_prohibited_at, MONDAY)
        self.assertEqual(result.next_change_at, MONDAY)
        self.assertIsNone(result.estimated_cost_cents)

    def test_loading_is_a_specific_authorization_and_activity(self):
        for profile in (
            CAR,
            PROFILES["profesional"],
            replace(GOODS, authorized=False),
            replace(GOODS, vehicle="car"),
        ):
            with self.subTest(profile=profile):
                self.assertEqual(check(synthetic("dum"), profile=profile).status, Status.PROHIBITED)
        missing = check(synthetic("dum"), profile=replace(GOODS, authorized=None))
        self.assertEqual(missing.status, Status.UNKNOWN)
        ok = check(synthetic("dum"), minutes=30, profile=GOODS)
        self.assertEqual(ok.status, Status.CONDITIONAL)
        self.assertEqual(ok.intervals[0].action, "validate_loading")
        over = check(synthetic("dum"), minutes=31, profile=GOODS)
        self.assertEqual(over.first_prohibited_at, MONDAY + 30 * MINUTE)

    def test_split_tariff_limit_not_restarted(self):
        segment = synthetic("pago")
        arrival = at("2026-12-14T13:30+01:00")
        result = check(segment, arrival, 180)
        self.assertEqual(
            [x.status for x in result.intervals],
            [Status.CONDITIONAL, Status.COMPATIBLE, Status.CONDITIONAL],
        )
        self.assertEqual(result.estimated_cost_cents, 240)
        over = check(segment, arrival, 241)
        self.assertEqual(over.first_prohibited_at, at("2026-12-14T17:30+01:00"))
        self.assertIsNone(over.estimated_cost_cents)

    def test_zero_missing_and_rounding(self):
        segment = synthetic("pago")
        arrival = at("2026-12-14T10:00+01:00")
        self.assertIsNone(check(segment, arrival, 30, Profile("car")).estimated_cost_cents)
        self.assertEqual(check(segment, arrival, 30, GOODS).estimated_cost_cents, 150)
        rate = replace(FREE, use=Use.PAID, hourly_cents=(("C", 100),))
        self.assertEqual(check(verified(rate), minutes=3).estimated_cost_cents, 5)
        self.assertEqual(check(verified(rate)).estimated_cost_cents, 2)
        self.assertEqual(check(verified(FREE)).estimated_cost_cents, 0)
        self.assertIsNone(check(segment, MONDAY, 90).estimated_cost_cents)

    def test_resident_in_another_sector(self):
        segment = verified(replace(FREE, use=Use.RESIDENT, sector="A"))
        self.assertEqual(
            check(segment, profile=replace(CAR, resident_sector="B")).status, Status.PROHIBITED
        )
        self.assertEqual(
            check(segment, profile=replace(CAR, resident_sector="A")).status, Status.CONDITIONAL
        )

    def test_partial_sign_or_unreviewed_data(self):
        for s in (
            replace(verified(FREE), scope_confirmed=False),
            replace(verified(FREE), reviewed=False),
        ):
            self.assertEqual(check(s).status, Status.UNKNOWN)
            self.assertIsNone(check(s).estimated_cost_cents)

    def test_works_without_a_confirmed_ban(self):
        result = check(replace(verified(FREE), nearby_works=True))
        self.assertEqual(result.status, Status.COMPATIBLE)
        self.assertIn("NEARBY_WORKS", result.warnings)
        self.assertEqual((result.occupancy, result.access), ("unknown", "unknown"))

    def test_tuesday_temporary_ban_has_defined_precedence(self):
        begin = at("2026-12-15T07:00+01:00")
        end = at("2026-12-15T15:00+01:00")
        segment = verified(FREE, Rule("event", Use.TEMPORARY_BAN, begin, end))
        result = evaluate(segment, CAR, begin - MINUTE, end + MINUTE)
        self.assertEqual(result.first_prohibited_at, begin)
        self.assertEqual(result.intervals[1].end, end)
        self.assertEqual(result.intervals[2].status, Status.COMPATIBLE)

    def test_municipal_holiday_and_missing_calendar(self):
        day = at("2026-12-13T09:00+01:00")  # Sunday, expressly included by this test schedule.
        rule = replace(FREE, windows=(Window(exclude_holidays=True),))
        segment = verified(rule)
        self.assertEqual(check(segment, day).intervals[0].reason, "CALENDAR_INCOMPLETE")
        calendar = Calendar(date(2026, 1, 1), date(2027, 1, 1), frozenset({day.date()}))
        segment = replace(segment, calendar=calendar)
        self.assertEqual(check(segment, day).status, Status.UNKNOWN)
        self.assertEqual(check(segment, MONDAY).status, Status.COMPATIBLE)
        self.assertEqual(check(verified(FREE), day).status, Status.COMPATIBLE)

    def test_overnight_uses_start_weekday(self):
        night = replace(FREE, windows=(Window(21 * 60, 7 * 60, frozenset({0})),))
        self.assertEqual(
            check(verified(night), at("2026-12-15T06:59+01:00")).status, Status.COMPATIBLE
        )
        self.assertEqual(
            check(verified(night), at("2026-12-15T07:00+01:00")).status, Status.UNKNOWN
        )

    def test_dst_duration_and_both_autumn_folds(self):
        paid = verified(replace(FREE, use=Use.PAID, hourly_cents=(("C", 60),)))
        for d, before, after, cents in (
            ("03-29", "+01:00", "+02:00", 60),
            ("10-25", "+02:00", "+01:00", 180),
        ):
            arrival = at(f"2026-{d}T01:30{before}")
            departure = at(f"2026-{d}T03:30{after}")
            self.assertEqual(evaluate(paid, CAR, arrival, departure).estimated_cost_cents, cents)
        window = replace(FREE, windows=(Window(135, 165),))
        result = check(verified(window), at("2026-10-25T02:00+02:00"), 120)
        offsets = [i.start.utcoffset() for i in result.intervals if i.status == Status.COMPATIBLE]
        self.assertEqual(offsets, [timedelta(hours=2), timedelta(hours=1)])

    def test_reject_ambiguous_nonexistent_or_imprecise_input(self):
        for value in ("2026-10-25T02:30", "2026-03-29T02:30+01:00", "2026-01-01T10:00:23+01:00"):
            with self.assertRaises(ValueError):
                at(value)
        for minutes in (-1, 0, 10081):
            with self.assertRaises(ValueError):
                check(verified(FREE), minutes=minutes)
        with self.assertRaises(ValueError):
            Profile("invalid")
        with self.assertRaises(ValueError):
            replace(verified(FREE), reviewed="false")
        with self.assertRaises(ValueError):
            Window(480.5, 720)

    def test_timezone_is_owned_by_the_segment(self):
        start = at("2026-12-14T08:30+01:00")
        segment = verified(replace(FREE, windows=(Window(480, 540),)))
        self.assertEqual(check(segment, start).status, Status.COMPATIBLE)
        canary = replace(segment, timezone="Atlantic/Canary")
        self.assertEqual(check(canary, start).status, Status.UNKNOWN)

    @settings(max_examples=20, derandomize=True)
    @given(split=st.integers(1, 119))
    def test_split_cost_for_exact_minute_rates_without_limits(self, split):
        rule = replace(FREE, use=Use.PAID, hourly_cents=(("C", 180),))
        segment = verified(rule)
        first = check(segment, MONDAY, split)
        second = check(segment, MONDAY + split * MINUTE, 120 - split)
        whole = check(segment, MONDAY, 120)
        self.assertEqual(
            whole.estimated_cost_cents, first.estimated_cost_cents + second.estimated_cost_cents
        )

    def test_unresolved_conflict_is_independent_of_order(self):
        ban = Rule("restriction", Use.BAN, START, END)
        a = check(verified(FREE, ban))
        self.assertEqual(a, check(verified(ban, FREE)))
        self.assertEqual(a.status, Status.UNKNOWN)
        self.assertEqual(a.intervals[0].evidence, ("free", "restriction"))

    def test_no_data_and_expiry_cannot_grant_access(self):
        outside = check(replace(verified(), covered=False))
        self.assertEqual(outside.status, Status.OUTSIDE)
        self.assertIsNone(outside.estimated_cost_cents)
        self.assertEqual(check(verified()).status, Status.UNKNOWN)
        result = check(verified(replace(FREE, valid_until=MONDAY + MINUTE)), minutes=2)
        self.assertEqual(result.status, Status.UNKNOWN)
        self.assertEqual(result.next_change_at, MONDAY + MINUTE)
        self.assertIsNone(result.estimated_cost_cents)

    @settings(max_examples=50, derandomize=True)
    @given(offset=st.integers(-60, 120), length=st.integers(1, 90))
    def test_overlap_property(self, offset, length):
        start = MONDAY + offset * MINUTE
        event = Rule("event", Use.TEMPORARY_BAN, start, start + length * MINUTE)
        segment = verified(FREE, event)
        result = check(segment, minutes=60)
        self.assertEqual(result.status == Status.PROHIBITED, offset < 60 and offset + length > 0)
        self.assertEqual(result, check(segment, minutes=60))
        self.assertEqual(sum((v.end - v.start for v in result.intervals), timedelta()), 60 * MINUTE)

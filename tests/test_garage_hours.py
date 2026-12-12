"""Published B11 hours, independent of price, permission or live availability."""

from unittest import TestCase
from unittest.mock import patch

from services.app.planner import local_time
from services.app.prices import access, garage_price, schedule
from services.ingestion.parking import catalog
from services.rules.model import Profile


class GarageHoursTests(TestCase):
    def test_published_timetables_and_unresolved_rows(self):
        blank = b'{"vehicle":"car","product":"rotation","entries":{}}'
        with patch("services.ingestion.parking.operator_bytes", return_value=blank):
            parks = catalog()[0]
        self.assertEqual(len(parks), 478)
        usable = [p for p in parks.values() if not p["alert"] and schedule(p["hours"])]
        self.assertEqual(len(usable), 437)
        quotes = [
            garage_price(
                park,
                Profile("car", "C"),
                local_time("2026-12-14T10:00"),
                local_time("2026-12-14T11:00"),
            )
            for park in parks.values()
        ]
        self.assertEqual(sum(q["entry"] is True for q in quotes), 436)
        self.assertTrue(all(q["cents"] is None for q in quotes))
        for uid in ("75990118348", "75990418880", "75990363680", "75990167169", "75990093569"):
            self.assertIsNone(schedule(parks["P-" + uid]["hours"]))

    def test_split_hours_check_both_instants_and_do_not_price_the_break(self):
        park = {
            "hours": "Dies Hores De dilluns a divendres de 09:00 h a 13:00 h i de 15:00 h a 19:00 h",
            "rotation": True,
            "height": None,
            "alert": False,
            "operator": {"minute_eur": "0.05", "hour_cents": 300},
        }
        a = local_time("2026-12-14T12:50")
        b = local_time("2026-12-14T15:00")
        hours = schedule(park["hours"])
        self.assertTrue(access(hours, a))
        self.assertFalse(access(hours, local_time("2026-12-14T13:00")))
        self.assertTrue(access(hours, b))
        quote = garage_price(park, Profile("car", "C"), a, b)
        self.assertEqual((quote["entry"], quote["exit"], quote["cents"]), (True, True, None))
        alerted = garage_price(park | {"alert": True}, Profile("car", "C"), a, b)
        self.assertIsNone(alerted["entry"])
        self.assertIsNone(alerted["exit"])

    def test_midnight_and_day_boundaries(self):
        hours = schedule(
            "Dies Hores de dilluns a dijous de 07.15 h a 00.00 h "
            "divendres i dissabte de 07.15 h a 01.00 h diumenge de 07.45 h a 00.00 h"
        )
        for when, expected in (
            ("2026-12-11T00:00", False),
            ("2026-12-11T07:15", True),
            ("2026-12-12T00:59", True),
            ("2026-12-12T01:00", False),
            ("2026-12-13T00:05", True),
            ("2026-12-14T00:00", False),
            ("2026-12-25T10:00", None),
            ("2026-12-27T00:30", None),
            ("2028-01-03T10:00", None),
        ):
            with self.subTest(when=when):
                self.assertIs(access(hours, local_time(when)), expected)
        weekdays = schedule("De dilluns a divendres de 07:30 h a 06:00 h")
        self.assertTrue(access(weekdays, local_time("2026-12-12T05:59")))
        self.assertIsNone(access(weekdays, local_time("2026-12-12T09:00")))

    def test_holiday_hours_override_the_ordinary_weekday_only_when_explicit(self):
        normal = "De dilluns a divendres de 06:00 h a 22:00 h"
        override = schedule(normal + " dissabtes i diumenges i festius de 10:00 h a 18:00 h")
        self.assertTrue(access(override, local_time("2026-12-11T09:00")))
        self.assertFalse(access(override, local_time("2026-12-25T09:00")))
        self.assertTrue(access(override, local_time("2026-12-25T10:00")))
        separate = schedule(normal + " i festius de 08:00 h a 14:00 h")
        self.assertFalse(access(separate, local_time("2026-12-25T14:00")))
        self.assertTrue(access(separate, local_time("2026-12-26T09:00")))
        extra = schedule("De dilluns a divendres i festius de 06:00 h a 22:00 h")
        self.assertTrue(access(extra, local_time("2026-12-26T10:00")))
        self.assertIsNone(schedule("De dilluns a divendres i vigília i festius de 6 a 22 h"))
        closed = schedule("De dilluns a divendres excepte festius de 9 a 13 h i de 14 a 18 h")
        self.assertFalse(access(closed, local_time("2026-12-25T09:00")))
        self.assertIsNone(access(closed, local_time("2026-12-26T09:00")))

    def test_unknown_clauses_and_overlapping_rows_fail_closed(self):
        valid = "Dies Hores De dilluns a divendres de 09:00 h a 18:00 h"
        for tail in (
            " dissabtes",
            " dissabtes de 09:60 h a 10:00 h",
            " dissabtes de 08:00 h a 24:01 h",
            " dissabtes de 08:00 h a 08:00 h",
            " divendres de 10:00 h a 20:00 h",
            " i de 13:00 h a 20:00 h",
            " excepte agost",
            " dissabtes i vigília de 9 a 12 h",
            " de dissabte a dissabte de 9 a 12 h",
            " festius de 9 a 10 h i festius de 8 a 11 h",
        ):
            with self.subTest(tail=tail):
                self.assertIsNone(schedule(valid + tail))

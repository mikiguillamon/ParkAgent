import json
import subprocess
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.ingestion import fetch, holidays
from services.ingestion.area import PUBLIC
from services.review.store import Ledger


def calendar(*, move=False, years=("2026", "2027")):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "CALSCALE:GREGORIAN"]
    for year in years:
        # Dates for unreviewed years are synthetic inputs, only used for rotation tests.
        days = PUBLIC["holidays"].get(year, PUBLIC["holidays"]["2026"])
        for day in days:
            key = f"{year}-{day}"
            start = date.fromisoformat("2027-05-18" if move and key == "2027-05-17" else key)
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:fixture-{key}",
                    "DTSTAMP:20260610T073314Z",
                    f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
                    f"DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}",
                    "SUMMARY:Prueba",
                    "END:VEVENT",
                ]
            )
    return "\r\n".join([*lines, "END:VCALENDAR"]).encode()


class HolidayTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.enterContext(patch.object(fetch, "RAW", self.directory))

    def test_collection_archives_the_source_without_applying_rules(self):
        raw = calendar()
        with patch.object(fetch, "download", return_value=raw) as download:
            data = holidays.collect()
        download.assert_called_once_with(fetch.FEST_ICS, "ics", limit=256 * 1024)
        source = data["source"]
        self.assertEqual(fetch.read_checked(source), raw)
        self.assertEqual(len(data["events"]), 28)
        self.assertEqual(source["reference"], "2026-06-10")
        self.assertIn("DTSTAMP", source["reference_kind"])
        self.assertTrue(source["terms_url"])
        self.assertIsNone(source["effective_at"])
        self.assertFalse(holidays.conflicts(json.loads(json.dumps(data))))

    def test_only_the_official_feed_is_allowed_and_redirects_are_refused(self):
        for url, kind in ((fetch.FEST_ICS + "?test", "ics"), (fetch.FEST_ICS, "json")):
            with self.assertRaises(ValueError):
                fetch.download(url, kind)
        response = subprocess.CompletedProcess([], 0, stdout="302 text/calendar\n" + fetch.FEST_ICS)
        with (
            patch.object(subprocess, "run", return_value=response) as run,
            self.assertRaises(ValueError),
        ):
            fetch.download(fetch.FEST_ICS, "ics")
        run.assert_called_once()

    def test_incomplete_or_ambiguous_calendars_are_rejected(self):
        raw = calendar()
        for invalid in (
            b"",
            raw[:-5],
            raw[: raw.index(b"BEGIN:VEVENT")] + raw.split(b"END:VEVENT\r\n", 1)[1],
            raw.replace(b"20260102", b"20260103", 1),
            raw.replace(b"fixture-2026-01-01", b"fixture-2026-01-06"),
            raw.replace(b"20260101", b"20260106").replace(b"20260102", b"20260107"),
            raw.replace(b"SUMMARY:", b"RRULE:FREQ=YEARLY\r\nSUMMARY:"),
            raw.replace(b"SUMMARY:", b"STATUS:CANCELLED\r\nSUMMARY:"),
            raw.replace(b"DTSTART;VALUE=DATE:", b"DTSTART:"),
        ):
            with self.assertRaises(ValueError):
                holidays.parse(invalid)

    def test_calendar_rotation_only_compares_reviewed_years_with_coverage(self):
        rotated = calendar(years=("2027", "2028"))
        # Dropping the current year is a gap. Dropping a finished year is normal.
        with self.assertRaisesRegex(ValueError, "2026"):
            holidays.parse(rotated, today=date(2026, 12, 31))
        with patch.object(fetch, "download", return_value=rotated):
            data = holidays.collect(today=date(2027, 1, 1))
        self.assertIn("2028-01-01", data["events"])
        self.assertFalse(holidays.conflicts(data))
        trace = {"cases": {}, "sources": {}}
        holidays.review(trace, data)
        self.assertFalse(trace["cases"])
        future = calendar(years=("2028", "2029"))
        with self.assertRaisesRegex(ValueError, "2027"):
            holidays.parse(future, today=date(2027, 1, 1))
        with patch.object(fetch, "download", return_value=future):
            self.assertFalse(holidays.conflicts(holidays.collect(today=date(2028, 1, 1))))
        with self.assertRaises(ValueError):
            holidays.parse(b"BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR", today=date(2028, 1, 1))

    def test_shifted_date_opens_two_stable_cases_and_never_approves_a_holiday(self):
        with patch.object(fetch, "download", return_value=calendar(move=True)):
            shifted = holidays.collect()
        rotated = calendar(move=True, years=("2027", "2028"))
        with patch.object(fetch, "download", return_value=rotated):
            new_year = holidays.collect(today=date(2027, 1, 1))
        with patch.object(fetch, "download", return_value=calendar()):
            matching = holidays.collect()
        self.assertEqual(holidays.conflicts(shifted), {"2027-05-17", "2027-05-18"})
        with closing(Ledger(self.directory / "simulation.sqlite3")) as db:

            def submit(index, data):
                trace = {"version": str(index), "cases": {}, "sources": {}}
                holidays.review(trace, data)
                dates = ("2026-12-11", f"2026-12-12T0{index}:00:00+00:00")
                with patch(
                    "services.review.store.snapshot", return_value=(trace, {}, dates, str(index))
                ):
                    db.sync(self.directory)

            submit(1, shifted)
            key = "BCN:FEST-2027-05-18:holiday_calendar"
            row = db.detail(key)
            self.assertFalse(row["can_ask"])
            evidence = row["history"][0]
            self.assertEqual(set(evidence["sources"]), {"FEST", "FEST-ICS"})
            issue = evidence["issue"]
            self.assertEqual(issue["right"]["record_id"], "fixture-2027-05-17")
            self.assertIsNone(issue["newest_reference"])
            self.assertIsNone(issue["newest_effective"])
            db.moderate(key, row["revision"], "take")
            db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
            submit(2, new_year)
            self.assertEqual(db.detail(key)["state"], "archived")
            self.assertTrue(db.detail(key)["present"])
            self.assertEqual(holidays.conflicts(new_year), holidays.conflicts(shifted))
            submit(3, matching)
            self.assertFalse(db.detail(key)["present"])
            submit(4, shifted)
            self.assertEqual(db.detail(key)["generation"], 2)

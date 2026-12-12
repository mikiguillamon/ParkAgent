"""Public refresh and publication tests use only the seed and disposable ledgers."""

import json
import shutil
import subprocess
from contextlib import closing
from copy import copy
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.app.planner import City
from services.delivery import update
from services.ingestion import curbs, unregulated
from services.ingestion.area import PUBLIC
from services.ingestion.fetch import version
from services.ingestion.parking import catalog
from services.ingestion.street import DEFAULT_DAY
from services.ingestion.street_sources import STREET_PIN
from services.review.store import Ledger, snapshot
from tests import seed_clock

BASE = update.DERIVED / version()[:12]


class ScheduleTests(TestCase):
    def test_server_waits_for_timer_and_catches_missed_slots(self):
        def due(server, at, **fields):
            return update.next_run(
                {"success": "2026-12-11T16:55:00+00:00", **fields},
                datetime.fromisoformat("2026-12-12T" + at + "+00:00"),
                server=server,
            )

        self.assertFalse(due("staging", "02:00"))
        self.assertFalse(due("staging", "04:34"))
        self.assertTrue(due("staging", "04:35"))
        self.assertFalse(due("production", "05:04"))
        self.assertTrue(due("production", "05:05"))
        morning = "2026-12-12T04:55:00+00:00"
        self.assertFalse(due("production", "16:48", success=morning))
        self.assertTrue(due("production", "17:05", success=morning))
        self.assertFalse(due("production", "17:49", started="2026-12-12T16:50:00+00:00"))
        self.assertTrue(due("production", "17:50", started="2026-12-12T16:50:00+00:00"))

    def test_local_midday_respects_summer_time(self):
        now = datetime.fromisoformat("2026-07-12T10:00:00Z")
        info = {"success": "2026-07-12T06:00:00Z"}
        self.assertFalse(update.next_run(info, now - timedelta(minutes=1)))
        self.assertTrue(update.next_run(info, now))

    def test_unexpected_error_does_not_stop_the_loop(self):
        with (
            patch.object(update, "status", return_value={}),
            patch.object(update, "run", side_effect=[KeyError(), {"status": "activated"}]) as job,
            patch.object(update.time, "sleep", side_effect=[None, None, KeyboardInterrupt()]),
            patch("builtins.print"),
            self.assertRaises(KeyboardInterrupt),
        ):
            update.refresh_while_open(Path("simulation.sqlite3"), "production")
        self.assertEqual(job.call_count, 2)
        job.assert_called_with(Path("simulation.sqlite3"), if_due=True, server="production")

    def test_slot_rechecked_under_lock(self):
        with TemporaryDirectory() as work, patch.object(update, "UPDATES", Path(work)):
            path = Path(work) / "simulation.sqlite3"
            with closing(Ledger(path)) as db:
                db.sync(BASE, paired_parking=catalog()[1])
            with (
                patch.object(update, "prepare", return_value="unchanged") as prepare,
                patch.object(update.regional, "refresh_all", return_value={}) as regions,
            ):
                self.assertEqual(update.run(path, if_due=True)["status"], "unchanged")
                self.assertEqual(update.run(path, if_due=True)["status"], "skipped")
                prepare.assert_called_once()
                regions.assert_called_once_with(path.resolve().parent)
            self.assertEqual(
                len((Path(str(path) + ".jobs") / "history.jsonl").read_text().splitlines()), 1
            )


class RefreshTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(cls.enterClassContext(TemporaryDirectory()))
        for name in ("tramos.geojson", "metricas.json", "discrepancias.json"):
            shutil.copyfile(BASE / name, cls.base / name)
        cls.layer = cls.base / "via/test"
        cls.layer.mkdir(parents=True)
        street = update.read(next((BASE / "via").glob("*/evidencias.json")))
        sources = street["sources"]
        signs = update.read(curbs.SIGN_PATH)
        lots = update.read(unregulated.EXTRACT)
        for key in ("B04", "B05", "B07", "B10"):
            sources[key]["sha256"] = key[-1] * 64
        for key in ("B04", "B05"):
            signs["hashes"][key] = sources[key]["sha256"]
        lots["B07"]["sha256"] = sources["B07"]["sha256"]
        lots["B10"] = sources["B10"]["sha256"]
        update.write(cls.layer / "evidencias.json", street)
        events = {f"{y}-{d}": d for y, days in PUBLIC["holidays"].items() for d in days}
        events["2026-12-15"] = "extra"
        data = {
            k: {"source": sources[k] | {"reference": "2026-12-12"}, "differences": {}}
            for k in ("B01", "B02", "B03")
        }
        data["B02"]["differences"]["82"] = [{"DESCRIPCIO": "9-20"}, {"DESCRIPCIO": "9-21"}]
        data["B01"]["differences"]["19"] = [[{"PLACES": "1"}], [{"PLACES": "2"}]]
        contrast = {
            "current": data,
            "calendar": {"source": sources["B10"], "events": events},
            "fiscal": {"status": "match", "source": sources["B10"]},
        }
        with (
            patch.object(curbs, "build_sign_index", return_value=json.dumps(signs)),
            patch.object(unregulated, "build", return_value=json.dumps(lots)),
        ):
            update.build_checks(cls.base, cls.layer, STREET_PIN, DEFAULT_DAY, contrast)
        cls.city = City(cls.base)
        cls.db = cls.enterClassContext(
            closing(Ledger(cls.base / "simulation.sqlite3", clock=seed_clock))
        )
        cls.db.sync(cls.base, paired_parking=catalog()[1])
        cls.body = {
            "profile": "visitor",
            "badge": "C",
            "authorized": False,
            "version": cls.city.version,
            "parking_version": cls.city.parking_version,
            "start": "2026-12-14T10:00",
            "end": "2026-12-14T11:00",
        }

    def quote(self, uid="19", **changes):
        return self.city.compare(self.db, self.body | {"ids": uid} | changes, True)[uid]

    def test_published_tariff_survives_new_inventories_and_capacity_only_changes(self):
        q = self.quote()
        self.assertEqual((q["rate_basis"], q["cents"]), ("published", 375))
        self.assertFalse(q["free_verified"])
        self.assertEqual(q["access"], "unknown")
        self.assertEqual(len(self.city.lots), 843)
        self.assertEqual(self.quote("84")["rate_check"], "sign")
        self.assertTrue(self.db.detail("BCN:19:area_csv")["history"][0]["issue"]["informational"])
        self.assertNotIn("BCN:19:area_csv", self.db.holds("19", self.city.version))

    def test_stale_download_withdraws_both_badges(self):
        night = {"start": "2026-12-16T22:00", "end": "2026-12-17T07:30"}
        self.assertIn("area_free_until", self.quote(**night))
        with patch.object(self.db, "clock", return_value=seed_clock() + timedelta(days=2)):
            q = self.quote()
            self.assertNotIn("rate_basis", q)
            self.assertEqual(q["rate_check"], "inventory")
            self.assertNotIn("area_free_until", self.quote(**night))
            self.assertFalse(self.quote(**night)["timing"]["free_hint"])

    def test_changed_fiscal_document_keeps_only_an_estimate(self):
        for status in ("changed", "unavailable"):
            with patch.dict(self.city.checks["fiscal"], status=status):
                q = self.quote()
                self.assertNotIn("rate_basis", q)
                self.assertEqual(q["rate_check"], "fiscal")
                self.assertFalse(q["free_verified"])

    def test_partial_quarter_and_b11_outage_do_not_stop_the_street_cycle(self):
        manifest = update.read(update.PIN)
        manifest["unmatched_periods"]["B01"] = ["2026_4T"]
        pinned = update.read(BASE / "metricas.json")["history"][-1]
        comparison = update.read(update.CHECK)["comparison"]
        rows = {k: {"rows": 1, "differences": {}} for k in update.fetch.SERIES}
        info = {}
        with (
            TemporaryDirectory() as work,
            patch.object(update, "DERIVED", Path(work)),
            patch.object(update.fetch, "discover", return_value=manifest),
            patch.object(update.area_csv, "quarterly", return_value=(manifest, {}, pinned)),
            patch.object(update.area_csv, "collect", return_value=rows),
            patch.object(update.dum, "collect", return_value={}),
            patch.object(update.dum, "compare", return_value=comparison),
            patch.object(update.holidays, "collect", return_value={"events": {}}),
            patch.object(update.fiscal, "collect", return_value={"status": "match"}),
            patch.object(
                update.street_sources, "collect", return_value={"license_expression": "CC-BY-4.0"}
            ),
            patch.object(
                update, "b11", side_effect=subprocess.CalledProcessError(22, "curl")
            ) as b11,
            patch.object(update, "fingerprint", return_value="same"),
        ):
            previous = Path(work) / self.city.version[:12]
            (previous / "inputs").mkdir(parents=True)
            shutil.copyfile(BASE / "metricas.json", previous / "metricas.json")
            (previous / "inputs/signature").write_text("same")
            for weekly in (True, False):
                scratch = Path(work) / str(weekly)
                scratch.mkdir()
                result = update.prepare(self.db, weekly, DEFAULT_DAY, scratch, info)
                self.assertEqual(result, "unchanged")
                self.assertEqual(info["checks"]["partial_periods"], ["2026_4T"])
                self.assertTrue(info["b11_pending"])
                for name in ("fuentes.json", "via.json"):
                    shutil.copyfile(scratch / "inputs" / name, previous / "inputs" / name)
            self.assertEqual(b11.call_count, 2)

    def test_gap_cannot_restore_a_price_or_erase_a_date_in_review(self):
        trace, places, dates, checksum = snapshot(self.base)
        key = "BCN:AREA-B02-82:area_csv"
        city = copy(self.city)
        with (
            TemporaryDirectory() as work,
            closing(Ledger(Path(work) / "simulation.sqlite3", clock=seed_clock)) as db,
        ):
            db.sync(self.base, paired_parking=catalog()[1])
            generation = db.detail(key)["generation"]
            for idx, cases in enumerate(({}, trace["cases"]), 1):
                city.version = f"simulation-{idx}"
                with db.db:
                    db._sync(
                        trace | {"version": city.version, "cases": cases},
                        places,
                        (dates[0], (seed_clock() + timedelta(hours=idx)).isoformat()),
                        checksum,
                        False,
                    )
                if idx == 1:
                    city.changed = {}
                    city.calendar_conflicts = set()
                    self.assertEqual(db.detail(key)["state"], "checking")
                    body = self.body | {"version": city.version, "ids": "7", "segment": "7"}
                    self.assertEqual(city.preview(db, body)["7"]["state"], "conflict")
                    self.assertIsNone(city.compare(db, body)["7"]["cents"])
                    self.assertTrue(city.stay(db, body)["review"])
                    self.assertFalse(city.stay(db, body | {"segment": "19"})["review"])
                    holiday = body | {
                        "ids": "19",
                        "start": "2026-12-15T10:00",
                        "end": "2026-12-15T11:00",
                    }
                    self.assertIsNone(city.compare(db, holiday)["19"]["cents"])
            self.assertEqual(db.detail(key)["generation"], generation + 1)
            self.assertEqual(len(db.detail(key)["history"]), 2)

    def test_shared_schedule_and_holiday_affect_only_dependent_queries(self):
        key = "BCN:AREA-B02-82:area_csv"
        self.assertIn(key, self.city.changed["7"])
        self.assertNotIn("19", self.city.changed)
        self.db.moderate(key, self.db.detail(key)["revision"], "take")
        self.db.moderate(key, self.db.detail(key)["revision"], "archive", "uncertain")
        self.assertIsNone(self.quote("7")["cents"])
        self.assertTrue(self.city.stay(self.db, self.body | {"segment": "7"})["review"])
        self.assertEqual(
            self.city.preview(self.db, self.body | {"ids": "7"})["7"]["state"], "conflict"
        )
        self.assertEqual(self.db.detail("BCN:FEST-2026-12-15:holiday_calendar")["state"], "open")
        self.assertIsNone(self.quote(start="2026-12-15T10:00", end="2026-12-15T11:00")["cents"])
        night = self.quote(start="2026-12-14T22:00", end="2026-12-15T00:00")
        self.assertNotIn("area_free_until", night)
        self.assertNotEqual(night["state"], "conflict")
        self.assertEqual(self.quote()["cents"], 375)

    def test_tampered_sidecar_cannot_be_loaded(self):
        path = self.layer / "checks.json"
        raw = path.read_bytes()
        try:
            path.write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "Contrastes modificados"):
                City(self.base)
            with self.assertRaisesRegex(ValueError, "Contrastes modificados"):
                self.db.sync(self.base)
            self.assertEqual(self.db.latest()["version"], self.city.version)
        finally:
            path.write_bytes(raw)

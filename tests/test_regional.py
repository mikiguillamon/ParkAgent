"""Portable, offline regional tests. All review writes go to disposable simulation ledgers."""

import json
import subprocess
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.regional import snapshot
from services.regional.availability import LiveBatch, instant, readings
from services.regional.catalog import GIRONA, VIGO, extract, fetch, read_catalog
from services.regional.review import quarantine
from services.review.store import Ledger

NOW = datetime(2026, 12, 12, 18, 30, tzinfo=UTC)
ROW = {
    "id": 1,
    "id_parking": 2,
    "nombre": "Prueba",
    "lon": -8.7,
    "lat": 42.24,
    "fechahora": "2026-12-12 19:28:00",
    "totalplazas": 180,
    "plazaslibres": 1,
    "ocupacion": 100,
}


def raw(*rows):
    return json.dumps(rows).encode()


def city(**kwargs):
    return extract(VIGO, raw(ROW | kwargs), NOW)


class RegionalTests(TestCase):
    def test_inventory_has_no_live_readings_or_permission(self):
        with patch("services.regional.availability.fetch") as download:
            amb, girona, vigo = snapshot()["cities"]
            download.assert_not_called()
        self.assertEqual(len(amb["places"]), 8)
        self.assertEqual(girona["features"], 1049)
        self.assertEqual(
            Counter(p["kind"] for p in girona["places"]),
            {"green": 187, "blue": 140, "lot": 30, "garage": 21},
        )
        self.assertEqual(len(vigo["places"]), 12)
        self.assertTrue(all(p["capacity"] is None for p in vigo["places"]))
        for dataset in (amb, girona, vigo):
            self.assertTrue(dataset["license_url"].startswith("https://"))
            self.assertEqual(len(dataset["sha256"]), 64)
            self.assertTrue(
                all({"cents", "free", "permission"}.isdisjoint(p) for p in dataset["places"])
            )
        with TemporaryDirectory() as work:
            file = Path(work) / "wrong.json"
            file.write_bytes(b"[]")
            with self.assertRaises(ValueError):
                read_catalog(file)

    def test_girona_only_explicit_public_general_lots(self):
        def place(i, **kwargs):
            return {
                "id": f"aparcament.{i}",
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": [
                        [
                            [
                                [484510, 4646470],
                                [484520, 4646470],
                                [484520, 4646480],
                                [484510, 4646470],
                            ]
                        ]
                    ],
                },
                "properties": {
                    "objectid": i,
                    "tipus": "Grans bosses",
                    "prioritat": "General",
                    "regulat": "no",
                    "titular": "públic",
                    "cost": "Gratuït",
                    "carrer": "C. Prova",
                    "numero": " ",
                    "identifica": "P Prova",
                    "places": 100,
                    **kwargs,
                },
            }

        obj = {
            "type": "FeatureCollection",
            "crs": {"properties": {"name": "urn:ogc:def:crs:EPSG::25831"}},
            "totalFeatures": 4,
            "numberMatched": 4,
            "numberReturned": 4,
            "features": [
                place(1),
                place(2, titular="privat"),
                place(3, regulat="si"),
                place(4, prioritat="PMR"),
            ],
        }
        places = extract(GIRONA, json.dumps(obj).encode(), NOW)["places"]
        self.assertEqual([p["id"] for p in places], ["1"])
        obj["numberMatched"] = 9
        with self.assertRaises(ValueError):
            extract(GIRONA, json.dumps(obj).encode(), NOW)

    def test_freshness_zero_negative_and_dst(self):
        def quote(now=NOW, **changes):
            return readings(raw(ROW | changes), city()["places"], now)

        self.assertEqual(quote()["2"]["free"], 1)
        self.assertEqual(quote(plazaslibres=0)["2"]["free"], 0)
        self.assertEqual(quote(NOW + timedelta(minutes=4)), {})
        self.assertEqual(quote(NOW - timedelta(minutes=3)), {})
        for change in (
            {"plazaslibres": -1},
            {"plazaslibres": True},
            {"plazaslibres": 181},
            {"totalplazas": 0},
            {"ocupacion": 30},
        ):
            self.assertFalse(quote(**change))
        self.assertIsNone(instant("2026-03-29 02:45:00"))
        self.assertIsNone(instant("2026-10-25 02:45:00"))
        self.assertEqual(instant("2026-07-12 14:30:00").hour, 12)

    def test_unknown_id_partial_batch_and_changed_geometry(self):
        for body in (
            raw(ROW | {"id": 3}),
            raw(ROW | {"lat": 42.23}),
            raw(ROW | {"nombre": "Otro"}),
            raw(),
            raw(ROW, ROW),
        ):
            with self.assertRaises(ValueError):
                readings(body, city()["places"], NOW)
        with self.assertRaises(ValueError):
            extract(VIGO, raw(ROW, ROW), NOW)

    def test_no_client_url_redirect_or_incorrect_mime(self):
        with patch("services.regional.catalog.subprocess.run") as run:
            with self.assertRaises(ValueError):
                fetch(VIGO | {"download": "https://example.invalid/"})
            run.assert_not_called()
            for header in (b"302 application/json", b"200 text/html"):
                run.return_value.stdout = b"[]\n" + header
                with self.assertRaises(ValueError):
                    fetch(VIGO)
                self.assertEqual(run.call_args.args[0][-1], VIGO["download"])
                self.assertNotIn("-L", run.call_args.args[0])

    def test_refresh_throttle_on_failure_and_cached_expiry(self):
        live = LiveBatch()
        places = city()["places"]
        with (
            patch("services.regional.availability.fetch", return_value=raw(ROW)) as download,
            patch("services.regional.availability.datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = NOW
            self.assertEqual(live.request(places)["status"], "ok")
            clock.now.return_value = NOW + timedelta(minutes=7)
            self.assertEqual(live.request(places)["status"], "expired")
            download.assert_called_once_with(VIGO)
            with live.lock:
                self.assertEqual(live.request(places)["status"], "busy")
            live.next_attempt = 0
            download.side_effect = subprocess.TimeoutExpired("curl", 4)
            self.assertEqual(live.request(places)["status"], "failed")
            self.assertFalse(live.request(places)["readings"])
            self.assertEqual(download.call_count, 2)

    def test_regional_review_is_local_and_tracks_identity(self):
        with TemporaryDirectory() as tmp, closing(Ledger(Path(tmp) / "simulation.sqlite3")) as db:
            base = city()

            def ingest(day, name):
                quarantine(
                    db, base, extract(VIGO, raw(ROW | {"nombre": name}), NOW + timedelta(days=day))
                )

            ingest(1, "Cambio")
            ingest(1, "Cambio")
            key = "VGO:2:regional_record"
            self.assertEqual(len(db.detail(key)["history"]), 1)
            db.moderate(key, 1, "take")
            db.moderate(key, 2, "archive", "uncertain")
            ingest(2, "Cambio")
            self.assertEqual(db.detail(key)["state"], "archived")
            ingest(3, "Otra")
            info = db.detail(key)
            self.assertEqual(info["state"], "open")
            self.assertEqual(info["generation"], 2)
            evidence = info["history"][0]["issue"]
            self.assertEqual(evidence["left"]["value"]["name"], "Prueba")
            self.assertEqual(evidence["right"]["value"]["name"], "Otra")
            self.assertIsNone(evidence["newest_reference"])
            ingest(4, "Prueba")
            self.assertFalse(db.detail(key)["present"])
            self.assertEqual(db.detail(key)["state"], "checking")
            ingest(5, "Otra")
            self.assertEqual(db.detail(key)["generation"], 3)
            self.assertEqual(len(db.detail(key)["history"]), 4)
            with self.assertRaises(ValueError):
                ingest(1, "Cambio antiguo")

"""Private offline field checks use disposable databases and synthetic values."""

import json
import subprocess
import unittest
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from services.delivery.server import Production, Staging
from services.review import signs
from services.review.store import Ledger


class SignTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = Ledger(
            self.root / "simulation.sqlite3", lambda: datetime(2026, 12, 12, 14, tzinfo=UTC)
        )
        self.addCleanup(self.db.close)
        self.cut(1)
        self.body = {
            "version": self.city.version,
            "segment": "8999",
            "side": "even",
            "arrow": "left",
            "stationary": True,
            "reviewed": True,
            "date": "2026-12-11",
            "day": "5",
            "answer": "hours",
            "hours": ["08:00", "18:00"],
            "method": "ocr",
        }

    def cut(self, n, *, last="Dv", geometry=1, missing=False):
        version = f"{n:064x}"
        base = self.root / str(n)
        base.mkdir()
        sources = {
            key: {
                "name": key,
                "reference": f"2026-12-{n:02}",
                "reference_kind": "Alta del ZIP" if key == "B02" else "Observación",
                "retrieved_at": f"2026-12-{n:02}T00:00:00+00:00",
                "sha256": "0" * 64,
                "effective_at": None,
            }
            for key in ["B02", "B08"]
        }
        items = ["10"] if missing else ["10", "8999"]
        addresses = {
            seg: {
                "ID_TRAM": seg,
                "barrio": "Prueba",
                "ADREÇA": "Calle del ejemplo",
                "incidencias": "",
                "ID_HORARIO": "26",
                "horario": f"de Dl a {last} de 08:00 a 18:00",
            }
            for seg in items
        }
        for name, value in {
            "tramos.geojson": {
                "features": [
                    {"properties": p, "geometry": {"position": geometry}}
                    for p in addresses.values()
                ]
            },
            "metricas.json": {"history": [{"ids": len(items)}], "issues_by_id": {}},
            "discrepancias.json": {"sources": sources, "cases": {}},
        }.items():
            (base / name).write_text(json.dumps(value | {"version": version}))
        self.db.sync(base)
        self.city = SimpleNamespace(sources=sources, addresses=addresses, version=version)

    def save(self, **change):
        return signs.record(self.db, self.city, self.body | change)

    def test_schedule_conflict_and_no_permission_after_archiving(self):
        report = self.save()
        self.assertEqual(report, {"id": "BCN:8999:sign:even:5", "comparison": "different"})
        self.assertEqual(self.save(), report)
        key = report["id"]
        first = self.db.detail(key)
        self.assertEqual(len(first["history"]), 1)
        item = first["history"][0]
        self.assertEqual(item["issue"]["left"]["record_id"], "26")
        self.assertEqual(item["issue"]["right"]["record_id"], item["sources"]["FIELD"]["sha256"])
        self.assertIn("Pares · ← · sábado · 08:00–18:00", item["issue"]["right"]["value"])
        self.assertEqual(item["issue"]["newest_reference"], "FIELD")
        self.assertIsNone(item["issue"]["newest_effective"])
        self.assertEqual(item["sources"]["FIELD"]["reference"], "2026-12-11")
        self.assertEqual(item["sources"]["B02"]["reference_kind"], "Alta del ZIP")
        self.assertFalse(first["can_ask"])
        self.db.moderate(key, first["revision"], "take")
        self.db.moderate(key, self.db.detail(key)["revision"], "archive", "right")
        self.cut(2)
        self.assertEqual(self.db.detail(key)["state"], "archived")
        self.cut(3, last="Ds")
        new = self.db.detail(key)
        self.assertEqual((new["generation"], new["state"]), (2, "open"))
        self.assertEqual(new["history"][0]["issue"]["comparison"], "same_hours")
        self.assertEqual(new["history"][-1]["issue"]["comparison"], "different")
        self.assertEqual(self.db.holds("8999", self.city.version), (key,))
        self.assertEqual(
            self.db.alerts(["8999"]), {"8999": [{"kind": "sign", "date": "2026-12-11"}]}
        )

    def test_same_cut_distinct_visits_sides_uncertainty_and_reappearance(self):
        key = self.save()["id"]
        self.save(hours=["08:00", "12:00", "15:00", "18:00"], date="2026-12-12")
        prior = self.db.detail(key)
        self.assertEqual(len(prior["history"]), 2)
        self.assertEqual(prior["generation"], 2)
        self.assertNotEqual(key, self.save(side="odd")["id"])
        self.assertEqual(self.save(side="unknown")["comparison"], "uncertain")
        self.assertEqual(self.save(arrow="unknown", day="0")["comparison"], "uncertain")
        self.assertEqual(self.save(day="1")["comparison"], "same_hours")
        self.cut(2, missing=True)
        self.assertFalse(self.db.detail(key)["present"])
        self.cut(3, geometry=2)
        current = self.db.detail(key)
        self.assertTrue(current["present"])
        self.assertEqual(current["history"][0]["issue"]["comparison"], "moved")
        self.assertEqual(current["history"][0]["issue"]["note"]["date"], "2026-12-12")
        self.assertEqual(current["generation"], 3)

    def test_no_unstructured_payload_stale_version_or_unconfirmed_observation(self):
        for changes in [
            {"photo": "bytes"},
            {"text": "ocr"},
            {"segment": "P-10"},
            {"version": "old"},
            {"stationary": False},
            {"reviewed": False},
            {"date": "2026-12-13"},
            {"arrow": "north"},
            {"hours": ["23:00", "01:00"]},
            {"hours": ["09:00", "12:00", "11:00", "13:00"]},
            {"answer": "absent"},
            {"day": "7"},
            {"side": "auto"},
            {"method": "gps"},
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.save(**changes)
        self.assertFalse(self.db.queue())

    def test_scan_is_disposable_grayscale_only_with_manual_fallback(self):
        raster = b"\x00\x14\x00\x14" + bytes(400)
        for payload in [
            b"not an image",
            raster[:-1],
            bytes(4),
            b"\x06\x41\x00\x14" + bytes(1601 * 20),
        ]:
            with self.assertRaisesRegex(ValueError, "raster"):
                signs.scan(payload)
        with (
            patch.object(signs, "executable", return_value=None),
            self.assertRaisesRegex(ValueError, "noReader"),
        ):
            signs.scan(raster)
        with (
            patch.object(signs, "executable", return_value="tesseract"),
            patch.object(subprocess, "run") as process,
        ):
            process.return_value.stdout = b"Dl a Ds 8:00 - 17.30"
            self.assertEqual(signs.scan(raster)["hours"], ["08:00", "17:30"])
            self.assertEqual(process.call_args.kwargs["input"], b"P5\n20 20\n255\n" + bytes(400))
            process.side_effect = subprocess.TimeoutExpired("tesseract", 10)
            with self.assertRaisesRegex(ValueError, "scanFailed"):
                signs.scan(raster)
            self.assertFalse(signs.READER.locked())
        for bad in ["12:00", "13:45 09:00", "09:00 - 12:00 14:00", "9:88 10:00"]:
            self.assertEqual(signs.draft(bad)["hours"], [])
        self.assertFalse(self.db.queue())

    def test_distributed_sites_exclude_forms_and_ocr_even_with_internal_access(self):
        origin = "https://park.example.invalid"
        public = Production(self.root / "nonexistent", origin)
        internal = Staging(self.root / "nonexistent", origin, "f" * 64)
        with patch.object(internal, "authenticated", return_value=True):
            for app in [public, internal]:
                for route in ["/senales", "/sign.js", "/sign.css", "/api/sign", "/api/sign-ocr"]:
                    for method in ["GET", "POST"]:
                        env = {
                            "PATH_INFO": route,
                            "HTTP_HOST": "park.example.invalid",
                            "REQUEST_METHOD": method,
                            "HTTP_ORIGIN": origin,
                            "wsgi.input": BytesIO(),
                        }
                        statuses = []
                        app(env, lambda status, _headers, out=statuses: out.append(status))
                        self.assertEqual(statuses, ["404 Not Found"])
            self.assertFalse((self.root / "nonexistent").exists())

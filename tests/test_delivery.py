import copy
import hashlib
import json
import unittest
from contextlib import closing
from datetime import datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from services.delivery import seed, update
from services.delivery.server import Staging, admin_digest
from services.ingestion.fetch import ROOT, check_terms, version
from services.ingestion.parking import catalog, operator_bytes
from services.review.store import Ledger

BASE = ROOT / "Data/derived/BCN" / version()[:12]


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def test_seed_validates_every_path_and_never_replaces_mutated_data(self):
        root = self.directory
        self.assertEqual(seed.restore(root), 9)
        self.assertEqual(seed.restore(root), 0)
        self.assertFalse((root / "review").exists())
        self.assertFalse((root / "private").exists())
        dest = root / next(iter(seed.members()))
        dest.write_text("changed")
        with self.assertRaises(ValueError):
            seed.restore(root)
        self.assertEqual(dest.read_text(), "changed")
        index = json.loads(seed.INDEX.read_bytes())
        index["files"]["../staging.key"] = "00"
        bad = update.write(root / "bad.json", index)
        with self.assertRaises(ValueError):
            seed.restore(root, index=bad)

    def test_no_operator_inputs_means_no_operator_prices(self):
        empty = operator_bytes(self.directory)
        with patch("services.ingestion.parking.operator_bytes", return_value=empty):
            parks, trace, _ = catalog()
            self.assertEqual(len(parks), 478)
            self.assertEqual(trace["metrics"]["issues"], 13)
            self.assertEqual(trace["metrics"]["prices"], 0)
            self.assertFalse(any(p["operator"] for p in parks.values()))

    def test_refuse_unsafe_feed(self):
        for row in ({}, {"license_id": "CC-BY-4.0", "token_required": "Yes"}):
            with self.assertRaises(ValueError):
                check_terms(row, "B08")
        for value in (0, 89, 126):
            with self.assertRaises(ValueError):
                update.verify_size(value, 100, "test")

    def test_pair_is_atomic_and_failure_does_not_replace_active_cut(self):
        path = self.directory / "test.sqlite3"
        trace = catalog()[1]
        bad = copy.deepcopy(trace)
        bad["locations"] = {}
        with closing(Ledger(path)) as db:
            with self.assertRaises(ValueError):
                db.sync(BASE, paired_parking=bad)
            self.assertIsNone(db.latest())
            self.assertFalse(db.db.execute("SELECT id FROM cases").fetchall())
            db.sync(BASE, paired_parking=trace)
            before = db.latest()["version"]
        with (
            patch.object(update, "UPDATES", self.directory),
            patch.object(update.regional, "refresh_all", return_value={}),
            patch.object(update, "gather", side_effect=ValueError("test")),
            self.assertRaises(ValueError),
        ):
            update.run(path)
        with closing(Ledger(path)) as db:
            self.assertEqual(db.latest()["version"], before)
            self.assertEqual(db.latest(True)["version"], trace["version"])
        self.assertEqual(update.status(path)["status"], "failed")

    def test_work_evidence_preserves_id_and_never_approves(self):
        import shutil

        target = self.directory / "base"
        for name in ("tramos.geojson", "metricas.json", "discrepancias.json"):
            target.mkdir(exist_ok=True)
            shutil.copyfile(BASE / name, target / name)
        layer = next((BASE / "via").glob("*/evidencias.json")).parent
        self.assertEqual(update.work_cases(target, layer), 296)
        with closing(Ledger(self.directory / "test.sqlite3")) as db:
            db.sync(target)
            h = db.detail("BCN:228:work_intersection")["history"][0]
            self.assertEqual(h["issue"]["left"]["record_id"], "228")
            self.assertEqual(h["issue"]["right"]["source"], "B10")
            self.assertIsNone(h["sources"]["B10"]["effective_at"])
            self.assertIn("lado sin confirmar", h["issue"]["left"]["value"])

    def test_local_schedule_uses_barcelona_day_and_retries_with_backoff(self):
        day = datetime.fromisoformat("2026-12-13T00:10:00+01:00")
        self.assertTrue(update.next_run({}, day))
        previous = {"started": "2026-12-12T08:00:00+00:00", "success": "2026-12-12T08:02:00+00:00"}
        self.assertTrue(update.next_run(previous, day))
        self.assertFalse(update.next_run(previous | {"started": "2026-12-12T23:01:00+00:00"}, day))
        self.assertFalse(update.next_run(previous | {"success": "2026-12-12T23:02:00+00:00"}, day))

    def test_snapshot_identity_ignores_fetch_time_but_checks_source_bytes(self):
        root = self.directory
        base = update.write(root / "area", {"files": [{"sha256": "base"}]})
        contrast = update.write(root / "dum", {"feeds": {"B08": {"sha256": "zones"}}})
        via = update.write(root / "via", {"files": {"B10": {"sha256": "works"}}})
        (root / "inventario.json").write_text("[]")

        def key():
            return update.fingerprint(
                [base, contrast, via], datetime.fromisoformat("2026-12-12").date(), root
            )

        before = key()
        update.write(via, {"files": {"B10": {"sha256": "works", "retrieved_at": "2026-12-12"}}})
        self.assertEqual(key(), before)
        update.write(via, {"files": {"B10": {"sha256": "changes"}}})
        self.assertNotEqual(key(), before)

    def test_authentication_and_server_specific_random_secret(self):
        key = self.directory / "staging.key"
        checksum = admin_digest(key)
        self.assertEqual(checksum, admin_digest(key))
        self.assertEqual(checksum, hashlib.sha256(key.read_bytes().strip()).hexdigest())
        self.assertEqual(key.stat().st_mode & 0o077, 0)
        self.assertNotEqual(checksum, admin_digest(self.directory / "another.key"))
        for origin, value in [("http://public.example", checksum), ("http://127.0.0.1:8787", "")]:
            with self.assertRaises(ValueError):
                Staging(key, origin, value)
        app = Staging(key, "http://127.0.0.1:8787", checksum)
        env = {
            "PATH_INFO": "/api/queue",
            "REQUEST_METHOD": "GET",
            "HTTP_HOST": "127.0.0.1:8787",
            "wsgi.input": BytesIO(),
        }
        for authorization in ("", "Basic abc", "Bearer abc", "Basic Zm9vOmJhcg=="):
            status = []
            app(
                env | {"HTTP_AUTHORIZATION": authorization},
                lambda code, headers, result=status: result.append(code),
            )
            self.assertEqual(status, ["401 Unauthorized"])

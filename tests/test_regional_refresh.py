"""Scheduled inventory checks write to independent, disposable regional databases."""

import io
import json
import subprocess
from contextlib import closing, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.ingestion.fetch import digest
from services.regional import review, snapshot
from services.regional.catalog import GIRONA, VIGO, extract, fetch
from services.regional.interchange import AMB, CAPABILITIES, DATA, DOWNLOAD, interchange
from services.review.store import Ledger

NOW = datetime(2026, 12, 13, 14, tzinfo=UTC)
WFS = (
    b'<WFS_Capabilities xmlns:ows="urn:ows"><ows:ServiceIdentification>'
    b"<ows:AccessConstraints>CC-BY 4.0 amb.cat</ows:AccessConstraints>"
    b"</ows:ServiceIdentification></WFS_Capabilities>"
)


def amb(capacity=35):
    data = json.loads(DATA.read_bytes())
    data["features"][0]["properties"]["CAPACITAT"] = capacity
    return json.dumps(data).encode()


def vigo():
    places = next(city for city in review.read_catalog() if city["code"] == "VGO")["places"]
    return json.dumps(
        [
            {
                "id_parking": int(p["id"]),
                "id": int(p["source_id"]),
                "nombre": p["name"],
                "lon": p["coords"][0],
                "lat": p["coords"][1],
            }
            for p in places
        ]
    ).encode()


class RegionalRefreshTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())) / "review"
        self.clock = self.enterContext(patch.object(review, "datetime", wraps=datetime))
        self.clock.now.return_value = NOW

    def test_check_terms_before_fetching_only_the_fixed_layer(self):
        with patch("services.regional.catalog.subprocess.run") as run:
            with self.assertRaises(ValueError):
                fetch(AMB | {"download": "https://example.invalid/"})
            run.assert_not_called()
            run.return_value.stdout = WFS.replace(b"CC-BY", b"other") + b"\n200 text/xml"
            with self.assertRaisesRegex(ValueError, "condiciones"):
                fetch(AMB)
            self.assertEqual(run.call_count, 1)
            run.reset_mock()
            run.side_effect = [
                subprocess.CompletedProcess([], 0, stdout=WFS + b"\n200 text/xml; charset=UTF-8"),
                subprocess.CompletedProcess([], 0, stdout=amb() + b"\n200 application/geo+json"),
            ]
            self.assertEqual(fetch(AMB), amb())
            self.assertEqual([c.args[0][-1] for c in run.call_args_list], [CAPABILITIES, DOWNLOAD])
            self.assertTrue(all("-L" not in c.args[0] for c in run.call_args_list))

    def test_reject_incomplete_layer_duplicates_and_invalid_station_properties(self):
        data = json.loads(amb())
        first = data["features"][0]
        for modified in (
            data | {"exceededTransferLimit": True},
            data | {"features": [first, first]},
            data | {"features": [first | {"id": 9}]},
            data | {"features": [first | {"geometry": {"type": "Point", "coordinates": [0, 0]}}]},
            json.loads(amb(0)),
            json.loads(amb(True)),
        ):
            with self.subTest(modified=modified), self.assertRaises(ValueError):
                extract(AMB, json.dumps(modified).encode(), NOW)

    def test_one_failure_cannot_prevent_other_reviews_or_publish_a_candidate(self):
        active = snapshot()
        feeds = {"VGO": vigo(), "AMB": amb(36)}

        def download(city):
            if city == GIRONA:
                raise OSError("private /tmp/private-name")
            return feeds[city["code"]]

        with patch.object(review, "fetch", side_effect=download):
            result = review.refresh_all(self.directory)
        self.assertEqual(result["GIR"]["status"], "failed")
        self.assertIsNone(result["GIR"]["retrieved_at"])
        self.assertNotIn("private", result["GIR"]["error"])
        self.assertFalse((self.directory / "regional-GIR.sqlite3").exists())
        for code, count, changes in (("AMB", 8, 1), ("VGO", 12, 0)):
            self.assertEqual(
                result[code],
                {
                    "status": "checked",
                    "records": count,
                    "changes": changes,
                    "retrieved_at": NOW.isoformat(),
                },
            )
            path = self.directory.parent / "raw" / code / digest(feeds[code])
            self.assertEqual(path.read_bytes(), feeds[code])
            with closing(Ledger(self.directory / f"regional-{code}.sqlite3")) as db:
                self.assertTrue(db.latest()["version"].startswith(code + "-"))
                self.assertEqual(len(db.queue()), changes)
        self.assertEqual(snapshot(), active)

    def test_amb_history_is_stable_and_separate_from_vigo(self):
        key = "AMB:83:regional_record"
        path = self.directory / "regional-AMB.sqlite3"

        def ingest(index, body):
            self.clock.now.return_value = NOW + timedelta(days=index)
            with patch.object(review, "fetch", return_value=body):
                return review.refresh(AMB, self.directory)

        self.assertEqual(ingest(0, amb(36))["changes"], 1)
        with closing(Ledger(path)) as db:
            row = db.detail(key)
            entry = row["history"][0]
            self.assertEqual(entry["issue"]["left"]["value"]["capacity"], 35)
            self.assertEqual(entry["issue"]["right"]["value"]["capacity"], 36)
            self.assertEqual(entry["issue"]["newest_download"], "candidate")
            self.assertIsNone(entry["issue"]["newest_reference"])
            self.assertIsNone(entry["issue"]["newest_effective"])
            self.assertEqual(entry["sources"]["candidate"]["terms_url"], CAPABILITIES)
            self.assertEqual(entry["sources"]["base"]["sha256"], interchange()["sha256"])
            self.assertFalse(row["can_ask"])
            db.moderate(key, row["revision"], "take")
            db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
            ingest(1, amb(36))
            self.assertEqual(db.detail(key)["state"], "archived")
            partial = json.loads(amb())
            partial["features"].pop()
            rejected = ingest(2, json.dumps(partial).encode())
            self.assertEqual(rejected["status"], "failed")
            self.assertIn("Cobertura", rejected["error"])
            self.assertEqual(len(db.detail(key)["history"]), 2)
            ingest(3, amb(37))
            self.assertEqual(db.detail(key)["generation"], 2)
            with self.assertRaisesRegex(ValueError, "independiente"):
                review.quarantine(db, review.read_catalog()[1], extract(VIGO, vigo(), NOW))
            self.assertTrue(db.detail(key)["present"])
            ingest(4, amb())
            self.assertFalse(db.detail(key)["present"])
            self.assertEqual(db.detail(key)["state"], "checking")
        self.assertEqual(interchange()["places"][0]["capacity"], 35)

    def test_cli_and_scheduled_job_use_the_same_files_and_reject_corruption(self):
        body = amb(36)
        output = io.StringIO()
        with (
            patch.object(review, "REVIEW", self.directory),
            patch("sys.argv", ["review", "AMB", "--refresh"]),
            patch.object(review, "fetch", return_value=body),
            redirect_stdout(output),
        ):
            review.main()
        (case,) = json.loads(output.getvalue())
        self.assertEqual(case["id"], "AMB:83:regional_record")
        original = self.directory.parent / "raw/AMB" / digest(body)
        original.write_bytes(b"corrupt")
        self.clock.now.return_value = NOW + timedelta(days=1)
        with patch.object(review, "fetch", return_value=body):
            self.assertEqual(review.refresh(AMB, self.directory)["status"], "failed")
        self.assertEqual(original.read_bytes(), b"corrupt")
        with closing(Ledger(self.directory / "regional-AMB.sqlite3")) as db:
            self.assertEqual(len(db.detail(case["id"])["history"]), 1)

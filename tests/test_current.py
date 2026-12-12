"""AREA current CSVs and unreviewed ZIPs, using only disposable synthetic data."""

import csv
import io
import json
import zipfile
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import UUID

from services.ingestion import current, fetch
from services.ingestion.tables import FIELDS, parse_csv

TERMS = "https://creativecommons.org/licenses/by/4.0/"


def export(key, value="original"):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=FIELDS[key].split())
    writer.writeheader()
    writer.writerow({current.COLUMNS[key]: "7", "ADREÇA" if key == "B01" else "DESCRIPCIO": value})
    return output.getvalue().encode()


class CompareTests(TestCase):
    def test_multiline_segment_preserves_every_piece_and_ignores_row_order(self):
        a = {"ID_TRAM": "7", "UTM_IX": "100", "ADREÇA": "Prova, 7"}
        b = a | {"UTM_IX": "110"}
        c = b | {"UTM_IX": "120"}
        other = a | {"ID_TRAM": "8"}
        before = [b, a, other]
        self.assertEqual(current.compare("B01", before, [other, a, b]), {})
        self.assertEqual(current.compare("B01", before, [other, c, a]), {"7": [[a, b], [a, c]]})
        self.assertEqual(current.compare("B01", before, [other, a]), {"7": [[a, b], [a]]})

    def test_additions_removals_and_changed_values_are_distinct(self):
        for key in ("B02", "B03"):
            field = current.COLUMNS[key]
            old = [{field: str(i), "DESCRIPCIO": "original"} for i in range(10)]
            change = old[0] | {"DESCRIPCIO": "revisar"}
            extra = old[-1] | {field: "10"}
            with self.subTest(key=key):
                self.assertEqual(
                    current.compare(key, old, [extra, change, *old[1:-1]]),
                    {"0": [old[0], change], "9": [old[9], None], "10": [None, extra]},
                )
                with self.assertRaisesRegex(ValueError, "ambigua"):
                    current.compare(key, old, [*old, old[0]])
                with self.assertRaisesRegex(ValueError, "cobertura"):
                    current.compare(key, old, old[:8])
                with self.assertRaisesRegex(ValueError, "cobertura"):
                    current.compare(key, old[:7], old)
        for bad in ("", "7A", "−1", "７"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Identificador"):
                current.compare("B01", [{"ID_TRAM": "7"}], [{"ID_TRAM": bad}])

    def test_holds_follow_both_references_without_duplicating_shared_codes(self):
        checks = {
            "current": {
                "B01": {"differences": {"1": []}},
                "B02": {"differences": {"2": [], "3": []}},
                "B03": {"differences": {"4": []}},
            },
            "pending": {
                "B01": {"differences": {}},
                "B02": {"differences": {"2": []}},
                "B03": {"differences": {"5": []}},
            },
        }
        props = {
            "ID_TRAM": "1",
            "ID_HORARIO": "2",
            "ID_HORARIO1": "3",
            "ID_TARIFA": "4",
            "ID_TARIFA1": "5",
        }
        self.assertEqual(
            current.holds(props, checks),
            (
                "BCN:1:area_csv",
                "BCN:AREA-B02-2:area_csv",
                "BCN:AREA-B02-2:area_zip",
                "BCN:AREA-B02-3:area_csv",
                "BCN:AREA-B03-4:area_csv",
                "BCN:AREA-B03-5:area_zip",
            ),
        )
        shared = {"ID_TRAM": "9", "ID_TARIFA": "4", "ID_TARIFA1": "4"}
        self.assertEqual(current.holds(shared, checks), ("BCN:AREA-B03-4:area_csv",))
        self.assertEqual(current.holds({"ID_TRAM": "8"}, checks), ())
        self.assertEqual(current.holds(props, {}), ())


class ExportTests(TestCase):
    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(fetch, "RAW", path))
        self.enterContext(patch.object(fetch, "PIN", path / "sources.json"))
        self.responses = {}
        self.download = self.enterContext(
            patch.object(fetch, "download", side_effect=lambda url, kind: self.responses[url, kind])
        )
        self.sources = {}
        self.tables = {}
        for i, (key, name) in enumerate(fetch.SERIES.items(), 1):
            dataset, resource = str(UUID(int=i)), str(UUID(int=10 + i))
            slug = name.lower()
            self.sources[key] = {
                "source_url": fetch.HOST + "/dataset/" + slug,
                "dataset_id": dataset,
                "publisher": "Prueba",
                "license_expression": "CC-BY-4.0",
                "terms_url": TERMS,
            }
            url = f"{fetch.HOST}/dataset/{dataset}/resource/{resource}/download"
            body = export(key)
            self.tables[key] = parse_csv(body, key)
            self.responses[url, "csv"] = body
            meta = {
                "id": dataset,
                "author": "Prueba",
                "name": slug,
                "state": "active",
                "license_id": "CC-BY-4.0",
                "license_url": TERMS,
                "resources": [
                    {
                        "id": resource,
                        "url": url,
                        "name": name + ".csv",
                        "state": "active",
                        "size": len(body),
                        "last_modified": "2026-07-14T05:30:00",
                    }
                ],
            }
            self.responses[fetch.API + slug, "json"] = json.dumps({"result": meta}).encode()
        fetch.PIN.write_text(json.dumps({"sources": self.sources}))

    def test_matching_csv_preserves_originals_dates_and_terms(self):
        report = current.collect(self.tables)
        self.assertEqual(report.keys(), fetch.SERIES.keys())
        for key, name in fetch.SERIES.items():
            self.assertEqual(report[key]["differences"], {})
            self.assertEqual(report[key]["rows"], 1)
            source = report[key]["source"]
            original = self.responses[fetch.API + name.lower(), "json"]
            resource = json.loads(original)["result"]["resources"][0]
            self.assertEqual(fetch.read_checked(source), export(key))
            self.assertEqual(fetch.blob(source["metadata_sha256"]).read_bytes(), original)
            self.assertEqual(source["distribution_id"], resource["id"])
            self.assertEqual(source["distribution_url"], resource["url"])
            self.assertEqual(source["license_expression"], "CC-BY-4.0")
            self.assertEqual(source["terms_url"], TERMS)
            self.assertEqual(source["reference"], "2026-07-14")
            self.assertIn("Modificación", source["reference_kind"])
            self.assertIsNotNone(datetime.fromisoformat(source["retrieved_at"]).utcoffset())
            self.assertIsNone(source["effective_at"])

    def test_reject_changed_license_access_or_identity(self):
        location = fetch.API + "trams", "json"
        original = self.responses[location]
        for update in ({"license_id": "other"}, {"token_required": "Yes"}):
            with self.subTest(update=update):
                data = json.loads(original)
                data["result"].update(update)
                self.responses[location] = json.dumps(data).encode()
                self.download.reset_mock()
                with self.assertRaisesRegex(ValueError, "licencia"):
                    current.collect(self.tables)
                self.download.assert_called_once_with(*location)
        self.responses[location] = original
        self.sources["B01"]["dataset_id"] = str(UUID(int=99))
        fetch.PIN.write_text(json.dumps({"sources": self.sources}))
        with self.assertRaisesRegex(ValueError, "identidad"):
            current.collect(self.tables)

    def quarterly(self, *periods):
        files = [{"period": "aux", "source_id": "BCN-BAR"}]
        for quarter, replacements in enumerate(periods, 1):
            period = f"2026_{quarter}T"
            for key, name in fetch.SERIES.items():
                filename = f"{period}_{name}.csv"
                archive = io.BytesIO()
                with zipfile.ZipFile(archive, "w") as z:
                    z.writestr(filename, export(key, replacements.get(key, "original")))
                files.append(
                    {
                        "source_id": key,
                        "period": period,
                        "name": filename + ".zip",
                        "sha256": fetch.archive(archive.getvalue()),
                        "distribution_id": f"{period}-{key}",
                        "url": f"https://example.invalid/{filename}.zip",
                        "created": f"2026-{3 * quarter:02}-01T12:00:00",
                        "retrieved_at": "2026-12-10T09:00:00+00:00",
                    }
                )
        pinned = {k: {"csv_sha256": fetch.digest(export(k))} for k in fetch.SERIES}
        manifest = {"files": files, "sources": self.sources}
        return current.quarterly(manifest, {"tables": pinned})

    def test_select_latest_complete_reviewed_trio_and_keep_auxiliary_files(self):
        manifest, actual, selected = self.quarterly({}, {})
        self.assertNotIn("pending", manifest)
        self.assertEqual(actual, self.tables)
        self.assertEqual(selected["period"], "2026_2T")
        # Matching files in separate periods cannot make up a reviewed trio.
        with self.assertRaisesRegex(ValueError, "revisada"):
            self.quarterly({"B01": "cambio"}, {"B02": "cambio"}, {"B03": "cambio"})
        manifest, actual, selected = self.quarterly({}, {}, {"B02": "tercero"}, {"B03": "cuarto"})
        self.assertEqual(actual, self.tables)
        self.assertEqual(selected["period"], "2026_2T")
        self.assertEqual({e["period"] for e in manifest["files"]}, {"aux", "2026_1T", "2026_2T"})
        pending = manifest["pending"]
        self.assertFalse(pending["B02"]["differences"])
        self.assertEqual(pending["B03"]["differences"]["7"][1]["DESCRIPCIO"], "cuarto")
        source = pending["B03"]["source"]
        self.assertEqual(source["distribution_id"], "2026_4T-B03")
        self.assertEqual(source["reference"], "2026-12-01")
        self.assertIn("Alta del ZIP", source["reference_kind"])
        self.assertEqual(source["retrieved_at"], "2026-12-10T09:00:00+00:00")
        self.assertIsNone(source["effective_at"])
        self.assertEqual(source["license_expression"], "CC-BY-4.0")
        # The next daily refresh uses the filtered manifest, before the next ZIP check.
        repeated, _, _ = current.quarterly(manifest, selected)
        self.assertEqual(repeated["pending"], pending)

    def test_csv_and_zip_retain_independent_comparisons_for_the_same_record(self):
        manifest, actual, _ = self.quarterly({}, {}, {"B02": "trimestre"})
        raw = json.loads(self.responses[fetch.API + "horaris", "json"])
        url = raw["result"]["resources"][0]["url"]
        self.responses[url, "csv"] = export("B02", "presente")
        live = current.collect(actual)
        live["B01"]["differences"]["7"] = [actual["B01"], None]
        trace = {"cases": {}, "sources": {k: {"reference": "2026-08-01"} for k in fetch.SERIES}}
        current.review(trace, live)
        current.review(trace, manifest["pending"], pending=True)
        removed = trace["cases"]["7"][0]
        self.assertIsNone(removed["right"]["value"])
        self.assertIsNone(removed["newest_reference"])
        self.assertEqual(json.loads(removed["left"]["value"]), actual["B01"])
        csv_case, zip_case = trace["cases"]["AREA-B02-7"]
        for issue, kind, value in ((csv_case, "csv", "presente"), (zip_case, "zip", "trimestre")):
            self.assertEqual(issue["issue"], "area_" + kind)
            self.assertEqual(issue["status"], "pending_review")
            self.assertEqual(issue["left"]["record_id"], "7")
            self.assertEqual(issue["right"]["record_id"], "7")
            self.assertEqual(issue["left"]["source"], "B02")
            self.assertEqual(issue["right"]["source"], "B02-" + kind.upper())
            self.assertEqual(json.loads(issue["left"]["value"]), actual["B02"][0])
            self.assertEqual(json.loads(issue["right"]["value"])["DESCRIPCIO"], value)
            self.assertIsNone(issue["newest_effective"])
        self.assertEqual(csv_case["newest_reference"], "B02")
        self.assertEqual(zip_case["newest_reference"], "B02-ZIP")
        self.assertEqual(trace["sources"]["B02-CSV"]["reference"], "2026-07-14")
        self.assertEqual(trace["sources"]["B02-ZIP"]["reference"], "2026-09-01")

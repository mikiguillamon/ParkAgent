import csv
import io
import json
import tempfile
import zipfile
from collections import Counter
from contextlib import redirect_stdout
from datetime import timedelta
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from services.ingestion import fetch
from services.ingestion.audit import issues_for, run, write_csv
from services.ingestion.dum import compare
from services.ingestion.fetch import CHECK, PIN, blob, digest, download, read_checked
from services.ingestion.tables import group_by_id, index_unique, load_series, parse_csv, unpack
from services.rules.demo import PROFILES, START, audit_candidate
from services.rules.engine import evaluate
from services.rules.model import Status


def zipped(name, content=b"test"):
    with io.BytesIO() as data:
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(name, content)
        return data.getvalue()


class IngestionTests(TestCase):
    def test_only_one_bounded_named_file(self):
        self.assertEqual(unpack(zipped("trams.csv"), "trams.csv"), b"test")
        for bad in ("../trams.csv", "/trams.csv", r"..\trams.csv", "trams.exe"):
            with self.assertRaises(ValueError):
                unpack(zipped(bad), bad)
        with self.assertRaises(ValueError):
            unpack(zipped("data.csv", b"x" * 100000), "data.csv")
        with self.assertRaises(ValueError):
            unpack(zipped("old.csv"), "new.csv")

    def test_schema_or_empty_csv_fails_closed(self):
        for body in (b"COLORS,pCOLOR,RGB\n", b"OTHER\n1", b"COLORS,pCOLOR,RGB\nA,1"):
            with self.assertRaises(ValueError):
                parse_csv(body, "BCN-COL")

    def test_duplicate_lookups_invalid_but_multiple_lines_valid(self):
        rows = [{"ID_TRAM": "12"}, {"ID_TRAM": "12"}]
        self.assertEqual(group_by_id(rows), {"12": rows})
        with self.assertRaises(ValueError):
            index_unique(rows, "ID_TRAM")

    def test_invalid_or_incomplete_series(self):
        item = {"source_id": "B01", "period": "2026_1T"}
        with self.assertRaises(ValueError):
            load_series([item, item])
        with self.assertRaises(ValueError):
            load_series([item, dict(item, period="2026_3T")])

    def test_secondary_references_and_missing_tariff(self):
        row = {
            "TIPUS_TRAM": "VM",
            "ID_TARIFA": "1",
            "ID_TARIFA1": "",
            "ID_HORARIO": "2",
            "ID_HORARIO1": "2",
            "COLOR_RGB": "RGB",
            "PLACES": "3",
        }
        schedules = {"2": {"DESCRIPCIO": "14:00"}, "3": {"DESCRIPCIO": "17:000"}}
        sources = (schedules, {"1": {}}, {"VM": {"RGB": "RGB"}})
        self.assertFalse(issues_for(row, *sources))
        row.update(ID_TARIFA1="0", ID_HORARIO1="3")
        self.assertEqual(issues_for(row, *sources), {"missing_tariff", "malformed_time"})

    def test_immutable_archive_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(fetch, "RAW", Path(tmp)):
            sha = fetch.archive(b"first")
            self.assertEqual(fetch.archive(b"first"), sha)
            blob(sha).write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                read_checked({"sha256": sha, "name": "demo"})
            with self.assertRaises(ValueError):
                fetch.archive(b"first")
            with self.assertRaises(ValueError):
                blob("../../invalid")

    def test_reject_unexpected_source_or_media(self):
        with self.assertRaises(ValueError):
            download("https://example.com/data", "csv")
        with patch.object(fetch.subprocess, "run") as process:
            process.return_value.stdout = "200 text/html\n"
            with self.assertRaises(ValueError):
                download(fetch.API + "trams", "json")
            process.return_value.stdout = "302 text/html\nhttps://example.com/other"
            with self.assertRaises(ValueError):
                download(fetch.API + "trams", "json")

    def test_avoid_formulas_in_field_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "test.csv"
            write_csv(out, ["A", "B"], [[" =1", "Carrer"]])
            self.assertEqual(out.read_text(encoding="utf-8-sig").splitlines()[1], "' =1,Carrer")

    def test_incompatible_contrast_fails_before_loading_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.json"
            wrong.write_text("{}")
            with self.assertRaisesRegex(ValueError, "otro inventario"):
                run(wrong, CHECK, Path(tmp))

    def test_contrast_uses_address_prefix_and_flags_text_not_ticket_counts(self):
        tables = {
            "B01": [
                {
                    "ID_TRAM": "50",
                    "ADREÇA": "123.- TEST",
                    "TIPUS_TRAM": "DUM",
                    "PLACES": "3",
                    "ID_HORARIO": "1",
                }
            ],
            "B02": [{"ID_HORARI": "1", "DESCRIPCIO": "Dl 08:00", "PARQUING_SOLS_DINS_HORARI": "1"}],
        }
        zone = {
            "idZonaDUM": 123,
            "plazas": 3,
            "tickets": 0,
            "horario": {"descripcion": "Dl  09:00", "soloEnHorario": 1},
        }
        data = {
            "result": {"fecha": "2026-01-01", "ListaDUMS": {"ZonaDUM": [zone]}, "totalTiques": 0}
        }
        feeds = {
            "B08": json.dumps(data).encode(),
            "B09": "register_id,timetable,modified\n1,,2026".encode("utf-16"),
        }
        with patch("services.ingestion.dum.read_checked", side_effect=lambda x: x):
            result = compare(tables, feeds)
        self.assertEqual(result["flags_by_id"], {"dum_text": ["50"]})
        self.assertEqual(result["matched"], 1)


def available():
    files = json.loads(PIN.read_bytes())["files"]
    return all(blob(f["sha256"]).exists() for f in files)


@skipUnless(available(), "Ejecuta python -m services.ingestion.fetch --restore")
class BarcelonaTests(TestCase):
    def test_reference_audit_and_field_selection(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            target = Path(tmp)
            run(PIN, CHECK, target)
            report = json.loads((target / "metricas.json").read_bytes())
            self.assertEqual(report, json.loads(PIN.with_name("metricas.json").read_bytes()))
            self.assertEqual(report["status"], "quarantine")
            self.assertEqual(report["references_resolved"], 10595)
            self.assertEqual(report["flagged_ids"], 928)
            self.assertEqual(len(report["history"]), 7)
            for key in fetch.SERIES:
                hashes = [v["tables"][key]["csv_sha256"] for v in report["history"]]
                self.assertEqual(len(set(hashes[1:])), 1)
                self.assertNotEqual(hashes[0], hashes[1])
            with (target / "muestra.csv").open(encoding="utf-8-sig") as file:
                visits = list(csv.DictReader(file))
            self.assertEqual(len({v["caso"] for v in visits}), 200)
            self.assertEqual(Counter(v["grupo"] for v in visits), {"ajuste": 40, "ciega": 160})
            self.assertNotIn("TIPUS_TRAM", visits[0])
            layer = json.loads((target / "tramos.geojson").read_bytes())
            props = [f["properties"] for f in layer["features"]]
            self.assertEqual(len({p["ID_TRAM"] for p in props}), 10596)
            self.assertTrue(all(p["lado"] is None for p in props))
            selected = [p for p in props if "caso" in p]
            self.assertFalse(any(p["incidencias"] for p in selected))
            self.assertEqual({p["caso"] for p in selected}, {v["caso"] for v in visits})
            for name in report["proposed_areas"]:
                counts = Counter(p["TIPUS_TRAM"] for p in selected if p["barrio"] == name)
                self.assertEqual(counts, {"DUM": 50, "VM": 25, "AZL": 25})
            with (
                patch("services.rules.demo.ROOT", target),
                patch("services.rules.demo.version", return_value=layer["version"]),
            ):
                source = target / "Data/derived/BCN" / layer["version"][:12]
                source.mkdir(parents=True)
                (target / "tramos.geojson").rename(source / "tramos.geojson")
                for key, status in (
                    (selected[0]["ID_TRAM"], Status.UNKNOWN),
                    ("8448", Status.UNKNOWN),
                    ("0000000", Status.OUTSIDE),
                ):
                    s, _ = audit_candidate(key)
                    for profile in PROFILES.values():
                        d = evaluate(s, profile, START, START + timedelta(minutes=30))
                        self.assertEqual(d.status, status)
                        self.assertIsNone(d.estimated_cost_cents)

    def test_repeatable_offline_output(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            output = Path(tmp)
            run(PIN, CHECK, output)
            hashes = {p.name: digest(p.read_bytes()) for p in output.iterdir()}
            run(PIN, CHECK, output)
            self.assertEqual(hashes, {p.name: digest(p.read_bytes()) for p in output.iterdir()})

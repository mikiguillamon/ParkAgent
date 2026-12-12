import csv
import io
import json
from contextlib import closing, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import shapely as geo

from services.ingestion import (
    audit,
    curbs,
    inventories,
    provenance,
    street,
    street_sources,
    unregulated,
)
from services.ingestion.fetch import CHECK, PIN, blob
from services.ingestion.street import DEFAULT_DAY, Layer, overlap
from services.ingestion.street_sources import STREET_PIN
from services.review.store import Ledger
from services.rules.demo import audit_candidate


class TraceTests(TestCase):
    def test_latest_publication_does_not_determine_effective_date(self):
        registry = {
            "A": {"reference": "2026-03-16", "retrieved_at": "2026-04-04"},
            "B": {"reference": "2026-03-17", "retrieved_at": "2026-04-02"},
        }

        def check(value=0):
            return provenance.record(
                "capacity",
                "Plazas",
                provenance.side("A", "1", 2),
                provenance.side("B", "2", value),
                registry,
            )

        self.assertEqual(check()["newest_reference"], "B")
        self.assertIsNone(check()["newest_effective"])
        for missing in ("", None):
            self.assertIsNone(check(missing)["newest_reference"])
        registry["A"]["effective_at"] = "2026-03-20"
        self.assertIsNone(check()["newest_effective"])
        registry["B"]["effective_at"] = "2026-03-15"
        self.assertEqual(check()["newest_effective"], "A")
        self.assertEqual(check()["status"], "pending_review")
        for blank in ("2026-03-17", None):
            registry["A"]["reference"] = blank
            self.assertIsNone(check()["newest_reference"])

    def test_missing_zone_and_secondary_reference_keep_the_right_ids(self):
        props = {
            "ID_TRAM": "12",
            "incidencias": "dum_missing, malformed_time, missing_tariff",
            "TIPUS_TRAM": "DUM",
            "ADREÇA": "0034 - VIA",
            "horario": "17:00",
            "horario1": "17:000",
            "ID_HORARIO": "20",
            "ID_HORARIO1": "21",
            "tarifa": "A",
            "ID_TARIFA": "2",
            "ID_TARIFA1": "9",
        }
        result = provenance.discrepancies([{"properties": props}], {"only_in_b08": [35]}, {}, {})
        absent, typo, fee = result["12"]
        self.assertEqual(absent["right"]["record_id"], "34")
        self.assertEqual(typo["left"]["record_id"], "21")
        self.assertEqual(fee["right"]["record_id"], "9")
        self.assertEqual(result["DUM-35"][0]["right"]["source"], "B08")
        self.assertTrue(
            all(case["newest_reference"] is None for cases in result.values() for case in cases)
        )


class StreetTests(TestCase):
    def test_access_and_license_checked_before_downloading_resource(self):
        slug = street_sources.SOURCES["B04"][0]
        for change in ({"token_required": "Yes"}, {"license_id": "restricted"}):
            package = {
                "result": {"name": slug, "state": "active", "license_id": "CC-BY-4.0", **change}
            }
            with patch.object(
                street_sources, "download", return_value=json.dumps(package).encode()
            ) as fetch:
                with self.assertRaises(ValueError):
                    street_sources.collect("B04")
                self.assertEqual(fetch.call_count, 1)

    def test_reject_broken_csv_and_duplicate_ids(self):
        header = "gis_id,descripcio,data_alta,data_baixa\n"
        row = "12,Poste,2026-01-01,\n"
        for text in ("bad\n", header + row + row, header + row + "1,extra\n", header):
            with (
                patch.object(inventories, "read_checked", return_value=text.encode()),
                self.assertRaises(ValueError),
            ):
                list(inventories.rows({"B06": {}}, "B06"))

    def test_sign_join_respects_dates_location_and_ambiguous_types(self):
        pt = {
            "X_ETRS89": "430000",
            "Y_ETRS89": "4580000",
            "ID_Suport": "1",
            "Data_Alta": "2026/12/12",
            "Data_Baixa": "",
        }
        labels = [
            {"Codi_Senyal": code, "Descripció_Senyal": label}
            for code, label in (("P", "Aparcament"), ("R", "Zona azul"), ("R", "Altres"))
        ]
        signals = [
            {**pt, "ID_Senyal": str(i), "Codi_Senyal": code, **extra}
            for i, (code, extra) in enumerate(
                [
                    ("P", {}),
                    ("R", {}),
                    ("?", {}),
                    ("P", {"Data_Baixa": "2026/12/12"}),
                    ("P", {"X_ETRS89": "430002"}),
                    ("P", {"Data_Alta": "2026/12/13"}),
                ]
            )
        ]
        rows = {"BCN-TIP": labels, "B05": [pt], "B04": signals}
        with patch.object(inventories, "rows", side_effect=lambda f, k: f[k]):
            items, stats = inventories.signs(rows, DEFAULT_DAY)
        self.assertEqual(stats["unresolved_support"], 1)
        self.assertEqual(stats["ambiguous_code"], 1)
        signs = items[0][1]["signals"]
        self.assertEqual([s["label"] for s in signs], ["Aparcament", None, None])
        self.assertEqual(signs[0]["since"], "2026-12-12")

    def test_short_or_multiple_reservations_cannot_identify_a_segment(self):
        line = geo.LineString([(0, 0), (10, 0)])
        short = geo.LineString([(0, 1), (3, 1)])
        close = geo.LineString([(1, 2), (11, 2)])
        self.assertFalse(overlap(short, line, 3))
        self.assertFalse(overlap(line, short, 3))
        self.assertTrue(overlap(line, close, 3))
        item = {"schedule": "8-20", "category": inventories.DUM}
        matches = Layer(
            "reservations", [(g, {**item, "id": n}) for n, g in enumerate((short, close))]
        ).near(line)
        flags = street.indicators(
            {"TIPUS_TRAM": "DUM", "incidencias": "dum_text"},
            {"posts": [], "works": [], "reservations": matches},
        )
        self.assertIn("dum_multiple", flags)
        self.assertNotIn("dum_schedule_for_review", flags)

    def test_works_require_dates_status_valid_area_and_deduplicate_by_code(self):
        work = {
            "codi": "ABC",
            "titol": "Obra",
            "estat": "En execució",
            "data_inici": "2026-12-12",
            "data_fi": "2026-12-12",
            "geometria_etrs89": geo.box(430010, 4580000, 430020, 4580010).wkt,
        }
        rows = [
            work,
            {**work, "geometria_etrs89": geo.box(430000, 4580000, 430004, 4580005).wkt},
            {**work, "codi": "old", "data_fi": "2026-12-11"},
            {**work, "codi": "future", "estat": "Prevista"},
            {**work, "codi": "bad", "geometria_etrs89": "invalid"},
        ]
        with patch.object(inventories, "rows", return_value=rows):
            items, stats = inventories.works({}, DEFAULT_DAY)
        self.assertEqual(stats["bad_geometry"], 1)
        self.assertEqual(stats["polygons"], 2)
        line = geo.LineString([(430001, 4580001), (430003, 4580003)])
        hits = Layer("works", items).near(line)
        self.assertEqual(len(hits), 1)
        self.assertTrue(hits[0]["intersects"])


def available():
    files = json.loads(PIN.read_bytes())["files"] + list(
        json.loads(STREET_PIN.read_bytes())["files"].values()
    )
    return all(blob(entry["sha256"]).exists() for entry in files)


@skipUnless(available(), "Requiere los originales locales de AREA y vía pública")
class PublicInventoryTests(TestCase):
    def test_reference_cross_and_origins(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            self.assertEqual(unregulated.build(), unregulated.EXTRACT.read_bytes())
            expected = {r[4]: r for r in curbs.PAIRS}
            for row in inventories.rows(json.loads(STREET_PIN.read_bytes())["files"], "B04"):
                if row["ID_Senyal"] in expected:
                    pair = expected.pop(row["ID_Senyal"])
                    self.assertEqual(row["Codi_Senyal"], "B-7ab")
                    self.assertEqual(row["ID_Suport"], pair[3])
                    self.assertEqual(inventories.day(row["Data_Alta"]).isoformat(), pair[5])
                    self.assertTrue(inventories.registered(row, DEFAULT_DAY))
                    text = row["Desc_Llegenda"].lower()
                    self.assertIn("blava", text)
                    self.assertIn("14", text)
                    self.assertIn("20", text)
                    self.assertIn("2h", text)
                    self.assertEqual("tiquet" in text, pair[0] != "11028")
            self.assertFalse(expected)
            root = Path(tmp)
            base = root / "Data/derived/BCN" / street.version()[:12]
            audit.run(PIN, CHECK, base)
            with (base / "discrepancias.csv").open(encoding="utf-8-sig") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 1199)
            self.assertTrue(
                all(
                    None not in row and row["vigencia_más_reciente"] == "No acreditada"
                    for row in rows
                )
            )
            self.assertEqual(sum(r["referencia_más_reciente"] == "B08" for r in rows), 384)
            self.assertEqual(sum(r["referencia_más_reciente"] == "B01" for r in rows), 392)
            with closing(Ledger(root / "Data/review/barcelona.sqlite3")) as ledger:
                ledger.sync(base)
                queue = ledger.queue()
                self.assertEqual(len(queue), len(rows) + 20 + 2 + 160 + 3 + 1)
                map_case = ledger.detail("BCN:19:area_map")["history"][0]
                check = map_case["issue"]
                self.assertEqual(check["left"]["record_id"], "19")
                self.assertIn("8 plazas", check["left"]["value"])
                self.assertEqual(check["right"]["record_id"], "ALI BEI, 42, C (VM)")
                self.assertIn("9 plazas", check["right"]["value"])
                self.assertIsNone(check["newest_reference"])
                self.assertIsNone(check["newest_effective"])
                self.assertEqual(map_case["sources"]["AREA-MAP"]["reference"], "2026-12-12")
                self.assertEqual(
                    {c["segment"] for c in queue if c["category"] == "blue_hours_only"},
                    {"555", "5272", "11028"},
                )
                self.assertEqual(sum(c["category"] == "hours_vh" for c in queue), 160)
                self.assertEqual(sum(c["category"] == "season_area" for c in queue), 20)
                self.assertEqual(sum(c["category"] == "episode_eco" for c in queue), 2)
                self.assertEqual(sum(c["can_ask"] for c in queue), 110)
                self.assertEqual(
                    sum(
                        c["question"] is not None and c["question"]["kind"] == "format"
                        for c in queue
                    ),
                    52,
                )
                case = ledger.detail("BCN:8999:dum_text")
                ledger.moderate(case["id"], case["revision"], "request")
            with patch("services.rules.demo.ROOT", root):
                segment, info = audit_candidate("8999")
                self.assertFalse(segment.reviewed)
                self.assertEqual(segment.review_holds, ("BCN:8999:dum_text",))
                self.assertEqual(info["comprobaciones"][0]["day"], "sábado")
                self.assertNotIn("left", info["comprobaciones"][0])
                self.assertEqual(info["discrepancias"][0]["right"]["record_id"], "1429")
                self.assertEqual(info["fuentes"]["B02"]["first_identical_period"], "2025_1T")
                self.assertEqual(info["fuentes"]["B08"]["reference"], "2026-12-11")
            target = base / "via"
            report = street.run(STREET_PIN, DEFAULT_DAY, base, target)
            self.assertEqual(
                report, json.loads(STREET_PIN.with_name("resumen-via-publica.json").read_bytes())
            )
            with (target / "contraste-dum.csv").open(encoding="utf-8-sig") as file:
                cases = list(csv.DictReader(file))
            self.assertEqual(len({case["ID_TRAM"] for case in cases}), 162)
            pau = next(case for case in cases if case["ID_TRAM"] == "8999")
            self.assertEqual(pau["alta_B07"], "2026-05-04")
            self.assertEqual(pau["referencia_más_reciente_B02_B08"], "B08")
            self.assertEqual(pau["solape_bilateral"], "True")
            free = json.loads((target / "libre-por-verificar.geojson").read_bytes())["features"]
            self.assertEqual(len(free), 844)
            self.assertTrue(
                all(
                    not f["properties"]["verified"] and f["properties"]["status"] == "unknown"
                    for f in free
                )
            )

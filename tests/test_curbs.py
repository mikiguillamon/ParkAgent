"""Portable except for the raw-input cross-check inside test_street."""

import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.ingestion import charging, curbs, dum, provenance, unregulated
from services.ingestion.fetch import ROOT, version
from services.ingestion.inventories import DUM
from services.review import signs
from services.review.schedules import compare
from services.review.store import Ledger

BASE = ROOT / "Data/derived/BCN" / version()[:12]


class CrossChecks(TestCase):
    def test_disputed_sources_kept_in_the_same_case_and_reimport(self):
        with TemporaryDirectory() as root, closing(Ledger(Path(root) / "simulation.sqlite3")) as db:
            db.sync(BASE)
            queue = db.queue()
            self.assertEqual(sum(r["category"] == "dum_reservation" for r in queue), 31)
            self.assertEqual(sum(r["category"] == "dum_text" for r in queue), 162)
            overlaps = [r for r in queue if r["category"] == "reservation_overlap"]
            self.assertEqual(len(overlaps), 123)
            self.assertEqual(len({r["segment"] for r in overlaps}), 123)
            self.assertTrue(all(not r["can_ask"] for r in overlaps))
            key = "BCN:736:reservation_overlap"
            note = db.detail(key)["history"][0]
            self.assertEqual(set(note["sources"]), {"B01", "B07"})
            issue = note["issue"]
            self.assertIn("VM", issue["left"]["value"])
            self.assertEqual(issue["left"]["record_id"], "736")
            self.assertEqual(issue["newest_reference"], "B01")
            self.assertIsNone(issue["newest_effective"])
            self.assertEqual(issue["right"]["record_id"], "95507")
            self.assertEqual(issue["right"]["category"], DUM)
            self.assertEqual(issue["right"]["registered"], "2022-09-12")
            self.assertEqual(issue["right"]["distance_m"], 0.98)
            self.assertFalse(issue["right"]["verified"])
            self.assertIn(key, db.holds("736", version()))
            orphaned = [r for r in queue if r["category"] == "ev_coverage"]
            self.assertEqual(len(orphaned), 41)
            for entry in orphaned:
                self.assertFalse(entry["can_ask"])
                incident = db.detail(entry["id"])["history"][0]["issue"]
                self.assertIsNone(incident["left"]["value"])
                self.assertTrue(incident["right"]["updated"])
                self.assertIsNone(incident["newest_reference"])
            self.assertEqual(sum(r["category"] == "free_work" for r in queue), 44)
            self.assertEqual(sum(r["category"] == "free_reserved" for r in queue), 9)
            timed = db.detail("BCN:L-111323:free_timed")
            self.assertFalse(timed["can_ask"])
            self.assertIn("20-8h", timed["history"][0]["issue"]["left"]["value"])
            self.assertEqual(
                db.detail("BCN:L-111594:free_reserved")["history"][0]["issue"]["right"][
                    "record_id"
                ],
                "111001",
            )
            pau = db.detail("BCN:8999:dum_text")
            note = pau["history"][0]
            self.assertEqual(note["issue"]["context"][0]["record_id"], "122014")
            self.assertEqual(note["issue"]["context"][0]["registered"], "2026-05-04")
            self.assertFalse(note["issue"]["context"][0]["verified"])
            self.assertEqual(set(note["sources"]), {"B02", "B08", "B07"})
            self.assertEqual(pau["question"]["minutes_per_week"], 720)
            self.assertEqual(pau["question"]["days"], ["sábado"])
            linked = Counter()
            for item in queue:
                if item["category"] == "dum_text":
                    ctx = db.detail(item["id"])["history"][0]["issue"].get("context")
                    if ctx:
                        linked[ctx[0]["alignment"]] += 1
            self.assertEqual(linked, {"B08": 21, "B02": 3, "neither": 1, "unreadable": 3})
            v = db.detail("BCN:9418:dum_hours_only")["history"][0]["issue"]
            self.assertEqual((v["left"]["value"], v["right"]["value"]), ("0", 1))
            self.assertEqual((v["left"]["record_id"], v["right"]["record_id"]), ("26", "1848"))
            self.assertEqual(v["newest_reference"], "B08")
            self.assertIsNone(v["newest_effective"])
            self.assertIn("BCN:9418:dum_text", db.holds("9418", version()))
            for uid in ("8975", "16943", "17330"):
                self.assertIn(f"BCN:{uid}:dum_reservation", db.holds(uid, version()))
            for uid in ("8507", "8707"):
                self.assertNotIn(f"BCN:{uid}:dum_reservation", db.holds(uid, version()))
            key = "BCN:555:blue_hours_only"
            record = db.detail(key)
            self.assertEqual(record["history"][0]["issue"]["context"][2]["record_id"], "2130053")
            db.moderate(key, record["revision"], "take")
            db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
            db.sync(BASE)
            self.assertEqual(db.detail(key)["state"], "archived")
            self.assertIn(key, db.holds("555", version()))
            self.assertEqual(pau, db.detail(pau["id"]))

    def test_all_competing_uses_preserved_in_one_case_without_claiming_a_curb(self):
        props = {
            "ID_TRAM": "1",
            "TIPUS_TRAM": "VM",
            "ID_HORARIO": "13",
            "ID_TARIFA": "54",
            "ADREÇA": "TEST",
        }
        sources = {"B01": {}, "B02": {}, "B03": {}, "B07": {}}
        pmr = {
            "id": "3",
            "category": "PMR",
            "aligned": True,
            "since": "2025-01-03",
            "distance_m": 2.3,
            "schedule": None,
        }
        dum_record = pmr | {"id": "2", "category": DUM, "schedule": "8-14h"}
        near = pmr | {"id": "4", "aligned": False}
        evidence = {"reservations": [pmr, near, dum_record]}
        for zone in ("VM", "AZL", "VR"):
            candidates = curbs.other_reservations(props | {"TIPUS_TRAM": zone}, evidence)
            self.assertEqual(candidates, [pmr, dum_record])
        self.assertEqual(curbs.other_reservations({"TIPUS_TRAM": "DUM"}, evidence), [pmr])
        self.assertEqual(curbs.other_reservations({"TIPUS_TRAM": "BUS"}, evidence), [])
        self.assertEqual(curbs.other_reservations(props, {}), [])
        case = curbs.overlap_case(props, candidates, sources)
        self.assertEqual(case, curbs.overlap_case(props, list(reversed(candidates)), sources))
        self.assertEqual(case["right"]["record_id"], "2")
        self.assertEqual(case["context"][0]["record_id"], "3")
        self.assertIsNone(case["context"][0]["schedule"])
        self.assertFalse(case["context"][0]["verified"])
        with TemporaryDirectory() as root:
            trace = {"cases": {}, "sources": sources}
            curbs.review_curbs(trace, [{"properties": props}], Path(root))
            self.assertEqual(trace["cases"], {})

    def test_independent_extraction_and_missing_licence_invalidate_the_layer(self):
        sources = json.loads(next((BASE / "via").glob("*/evidencias.json")).read_bytes())["sources"]
        rows = curbs.free_records(sources)
        self.assertEqual(len(rows), 844)
        self.assertEqual(len({r["id"] for r in rows}), 844)
        self.assertEqual(sum(r["capacity"] is None for r in rows), 4)
        self.assertEqual(sum(bool(r["area"] and r["address"]) for r in rows), 843)
        self.assertEqual(sum(bool(r["hours"]) for r in rows), 1)
        self.assertEqual(sum(bool(r["near_area"]) for r in rows), 18)
        self.assertEqual(sum(bool(r["near_reservations"]) for r in rows), 352)
        self.assertEqual(sum(bool(r["aligned_reservations"]) for r in rows), 9)
        self.assertEqual(sum(bool(r["works"]) for r in rows), 44)
        self.assertEqual(
            sum(
                bool(
                    r["area"]
                    and not r["near_area"]
                    and not r["near_reservations"]
                    and not r["works"]
                )
                for r in rows
            ),
            457,
        )
        self.assertTrue(all(not {"cents", "permit", "availability"} & r.keys() for r in rows))
        rows[0]["lines"][0][0][0] = 0
        self.assertGreater(curbs.free_records(sources)[0]["lines"][0][0][0], 2)
        for change in (
            {"sha256": "updated"},
            {"license_expression": None},
            {"url": "https://example.invalid/"},
        ):
            stale = sources | {"B07": sources["B07"] | change}
            self.assertEqual(curbs.free_records(stale), [])
            trace = {"sources": stale, "cases": {}}
            unregulated.review(trace)
            self.assertEqual(trace["cases"]["L-BCN"][0]["issue"], "free_source")
        for k, field in (("B01", "near_area"), ("B10", "works")):
            changed = curbs.free_records(sources | {k: {"sha256": "updated"}})
            self.assertTrue(changed)
            self.assertTrue(all(r[field] is None for r in changed))
        with patch.object(unregulated, "CHECKSUM", "changed"):
            self.assertEqual(curbs.free_records(sources), [])
        self.assertEqual(len(curbs.free_records(sources)), 844)

    def test_charger_status_needs_location_station_and_port(self):
        def pack(*ids, status="AVAILABLE", updated="2026-12-11T12:00:00+01:00"):
            return json.dumps(
                {
                    "gelfs_version": "0.96",
                    "locations": [
                        {
                            "id": key,
                            "stations": [
                                {
                                    "id": "4",
                                    "ports": [
                                        {
                                            "id": "1",
                                            "last_updated": updated,
                                            "port_status": [{"status": status}],
                                        }
                                    ],
                                }
                            ],
                        }
                        for key in ids
                    ],
                }
            ).encode()

        observed = charging.differences(pack("2"), pack("2", "3"))
        self.assertEqual((observed["ports"], observed["statuses"]), (1, 2))
        self.assertEqual(observed["unmatched"][0]["id"], "3-4-1")
        self.assertIsNone(observed["unmatched"][0]["points"])
        changed = charging.differences(pack("2"), pack("2", status="RESERVED"))
        self.assertEqual(changed["unmatched"][0]["points"]["status"], ["AVAILABLE"])
        self.assertEqual(changed["unmatched"][0]["feed"]["status"], ["RESERVED"])
        with self.assertRaises(ValueError):
            charging.index(pack("2", "2"))
        with self.assertRaises(ValueError):
            charging.index(pack("2", updated="2026-12-11T12:00"))

    def test_independent_cross_check_complementary_uses_are_unverified(self):
        sources = json.loads(next((BASE / "via").glob("*/evidencias.json")).read_bytes())["sources"]
        pairs = {"555": "15524", "5272": "15523", "11028": "15522"}
        found = {}
        for f in json.loads((BASE / "tramos.geojson").read_bytes())["features"]:
            p = f["properties"]
            hint = curbs.mixed_context(p, sources)
            if hint:
                found[p["ID_TRAM"]] = hint
                self.assertFalse(hint["verified"])
                self.assertIn("Acera sin confirmar", hint["es"])
                self.assertIn("Vorera sense confirmar", hint["ca"])
                self.assertIsNone(curbs.mixed_context(p | {"ID_HORARIO1": "12"}, sources))
                self.assertIsNone(curbs.mixed_context(p, sources | {"B04": {"sha256": "changed"}}))
        self.assertEqual(set(found), set(pairs.keys()) | set(pairs.values()))
        for uid, other in pairs.items():
            self.assertEqual(found[uid], found[other])

    def test_b07_text_not_guessed_and_opposite_curb_never_merged(self):
        week = curbs.reservation_week("Lab de dill a dv de 7 a 8 h i de 10 a 16 h Temps màx 30?")
        self.assertEqual(week[0], ["07:00–08:00", "10:00–16:00"])
        self.assertFalse(week[5])
        text = "Lab. Dill.-Div. 8-20h i diss 8-14h Temps màx 30?"
        self.assertEqual(curbs.reservation_week(text)[5], ["08:00–14:00"])
        for bad in (
            text + " excepte motos",
            "Dill-Diss 8-14h i 13-16h",
            "Dill-Diss 20-8h",
            "Dill-Diss 9:60-11h",
        ):
            with self.assertRaises(ValueError):
                curbs.reservation_week(bad)
        props = {"TIPUS_TRAM": "DUM", "horario": "de Dl a Dv de 08:00 a 20:00"}
        candidate = {"category": DUM, "aligned": True, "schedule": text}
        for items, expected in (
            ([], False),
            ([candidate], True),
            ([candidate, candidate], False),
            ([candidate | {"aligned": False}], False),
        ):
            self.assertIs(curbs.reservation_conflict(props, {"reservations": items}), expected)
        self.assertFalse(
            curbs.reservation_conflict(props | {"TIPUS_TRAM": "VM"}, {"reservations": [candidate]})
        )

    def test_tariff_changed_identity_duplicates_flags_and_missing_values(self):
        row = {
            "ID_TRAM": "123",
            "ADREÇA": "14.- TEST",
            "TIPUS_TRAM": "DUM",
            "PLACES": "3",
            "ID_HORARIO": "1",
            "ID_TARIFA": "58",
        }
        rate = {
            "ID_TARIFA": "58",
            "CODI_TARIFA": "CYD",
            "TIPUS_FRACCIO": "0",
            "DESCRIPCIO": "AREADUM temps.max.Est.30min",
            "TEMPS_MAXIM": "30",
            "IMPORT_FRACCIO": "0",
            "IMPORT_MAXIM": "0",
        }
        tables = {
            "B01": [row],
            "B02": [{"ID_HORARI": "1", "DESCRIPCIO": "Dl", "PARQUING_SOLS_DINS_HORARI": "0"}],
            "B03": [rate],
        }
        daily = {
            "descripcion": rate["DESCRIPCIO"],
            "tipoFraccion": "per minuts",
            "tiempoMaximo": " 30.00",
            "importeMaximo": " 0.0",
            "importeFraccion": "0",
        }
        zone = {
            "idZonaDUM": 14,
            "plazas": 3,
            "tickets": 0,
            "horario": {"descripcion": "Dl", "soloEnHorario": 0},
            "tarifa": daily,
        }

        def compare_zones(*zones):
            data = {
                "result": {"fecha": "2026-12-11", "totalTiques": 0, "ListaDUMS": {"ZonaDUM": zones}}
            }
            feeds = {
                "B08": json.dumps(data).encode(),
                "B09": "register_id,timetable,modified\n1,,2026".encode("utf-16"),
            }
            with patch.object(dum, "read_checked", side_effect=lambda x: x):
                return dum.compare(tables, feeds)

        self.assertFalse(compare_zones(zone)["flags_by_id"])
        changed = compare_zones(zone | {"tarifa": daily | {"importeFraccion": "1.0"}})
        self.assertEqual(changed["flags_by_id"], {"dum_tariff": ["123"]})
        props = row | {"incidencias": "dum_tariff"}
        registry = {"B03": {"reference": "2026-10-01"}, "B08": {"reference": "2026-12-11"}}
        issue = provenance.discrepancies([{"properties": props}], changed, {}, registry)["123"][0]
        self.assertEqual(json.loads(issue["right"]["value"])["importeFraccion"], "1.0")
        self.assertEqual(json.loads(issue["left"]["value"])["IMPORT_FRACCIO"], "0")
        self.assertEqual((issue["right"]["record_id"], issue["newest_reference"]), ("14", "B08"))
        for bad in (None, False, 2, "1"):
            with self.assertRaises(ValueError):
                compare_zones(zone | {"horario": zone["horario"] | {"soloEnHorario": bad}})
        with self.assertRaises(ValueError):
            compare_zones(zone, zone)
        for item in (row | {"ID_TRAM": "2"}, row | {"ADREÇA": "3.- OTRA"}):
            tables["B01"] = [row, item]
            with self.assertRaises(ValueError):
                compare_zones(zone)
        tables["B01"] = [row]
        tables["B02"][0]["PARQUING_SOLS_DINS_HORARI"] = ""
        with self.assertRaises(ValueError):
            compare_zones(zone)


class DraftTests(TestCase):
    def test_fictitious_arrows_split_and_exception_text_in_both_languages(self):
        for text, arrow in (
            ("← Lunes a viernes 08:00-11:00 y 15:00-17:00", "left"),
            ("Dilluns a dissabte 8h a 11h i 15h a 17h →", "right"),
            ("<==> Dl-Ds 08.00-11.00 i de 15.00 a 17.00", "both"),
        ):
            draft = signs.draft(text)
            self.assertEqual(draft["hours"], ["08:00", "11:00", "15:00", "17:00"])
            self.assertEqual(draft["arrow_hint"], arrow)
            self.assertNotIn("side", draft)
        for text, warning in (
            ("Dill-Diss 08:00-15:00 excepte festius", "exception"),
            ("8h a 17h salvo autorizados", "exception"),
            ("← 8h a 17h →", "arrows"),
            ("Dl-Dv 8h a 14h Ds 15h a 17h", "days"),
            ("lunes 08:00 a 14:00 y de 11:00 a 17:00", "overlap"),
            ("08:00 a 17:00 18:000", "invalid"),
        ):
            draft = signs.draft(text)
            self.assertEqual(draft["hours"], [])
            self.assertEqual(draft["warning"], warning)

    def test_review_impact_is_symmetric_difference_not_duration(self):
        a, b = "de Dl a Dv de 08:00 a 13:00", "de Dl a Dv de 09:00 a 14:00"
        self.assertEqual(compare(a, b)["minutes_per_week"], 600)
        self.assertEqual(compare(b, a)["minutes_per_week"], 600)

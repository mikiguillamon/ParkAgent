import copy
import json
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from services.app.planner import City, local_time
from services.app.prices import (
    Rate,
    access,
    garage_price,
    manual_price,
    meter,
    minutes,
    schedule,
    street_price,
)
from services.app.streets import GRAPH
from services.ingestion.fetch import ROOT, blob, read_checked, version
from services.ingestion.parking import CUT, catalog, extract, normalize
from services.ingestion.parking_refs import B11, ceiling_group
from services.review.community import Community
from services.review.store import Ledger
from services.rules.model import Profile
from tests.simulation import fixtures

BASE = ROOT / "Data/derived/BCN" / version()[:12]
VISITOR = Profile("car", "C")
NORD = "P-93308083222"
CAMBO = "P-92086029366"
ENTRY = local_time("2026-12-14T10:00")
EXIT = local_time("2026-12-14T11:00")


class SimulationCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(fixtures())


class PriceTests(SimulationCase):
    def test_manual_estimates_do_not_accept_implicit_free_or_extra_fields(self):
        body = {
            "start": "2026-12-14T10:00",
            "end": "2026-12-14T11:00",
            "amount": "0,040000",
            "fraction": "1",
            "minimum": "0",
            "cap": "",
        }
        self.assertEqual(manual_price(body, ENTRY, EXIT)["cents"], 240)
        self.assertEqual(
            manual_price(body | {"amount": "1.75", "fraction": "15", "cap": "5.25"}, ENTRY, EXIT)[
                "cents"
            ],
            525,
        )
        for change in (
            {"amount": "0"},
            {"amount": "NaN"},
            {"cap": "-1"},
            {"fraction": "0"},
            {"minimum": "-5"},
            {"segment": "8999"},
        ):
            with self.assertRaises(ValueError):
                manual_price(body | change, ENTRY, EXIT)

    def test_fraction_minimum_midnight_and_cap(self):
        start = local_time("2026-12-14T23:44")
        end = local_time("2026-12-15T00:01")
        rate = Rate(Decimal("1.45"), 15, 10)
        rates = [(start, end, rate)]
        self.assertEqual(meter(start, end, rates)["cents"], 290)
        result = meter(start, end, rates, Decimal("2.00"))
        self.assertEqual(result["cents"], 345)
        self.assertEqual([p["minutes"] for p in result["parts"]], [16, 1])
        tiny = local_time("2026-12-14T23:46")
        self.assertEqual(
            meter(start, tiny, [(start, tiny, Rate(Decimal(".1"), 1, 10))])["cents"], 100
        )

    def test_changes_round_once_and_missing_period_is_not_free(self):
        split = local_time("2026-12-14T10:30")
        a, b = Rate(Decimal("0.040001")), Rate(Decimal("0.051234"))
        first = (ENTRY, split, a)
        self.assertEqual(meter(ENTRY, EXIT, [first, (split, EXIT, b)])["cents"], 274)
        self.assertIsNone(meter(ENTRY, EXIT, [first]))
        self.assertIsNone(meter(ENTRY, EXIT, [(split, EXIT, b)]))
        with self.assertRaises(ValueError):
            meter(ENTRY, EXIT, [first, (ENTRY, EXIT, b)])
        with self.assertRaises(ValueError):
            meter(ENTRY, EXIT, [(ENTRY, EXIT, Rate(Decimal(1), 0))])

    def test_meter_counts_real_minutes_in_both_dst_transitions(self):
        for day, n in [("2026-03-29", 60), ("2026-10-25", 180)]:
            start, end = local_time(day + "T01:30"), local_time(day + "T03:30")
            self.assertEqual(minutes(start, end), n)
            self.assertEqual(
                meter(start, end, [(start, end, Rate(Decimal("0.1")))])["cents"], 10 * n
            )

    def test_windows_holidays_and_vehicle(self):
        props = {
            "TIPUS_TRAM": "AZL",
            "ID_TARIFA": "46",
            "tarifa": "A",
            "tarifa1": None,
            "ID_TARIFA1": "",
            "ID_HORARIO": "82",
            "ID_HORARIO1": "82",
            "horario1": "de Dl a Dv  de 09:00 a 20:00",
            "incidencias": "",
            "horario": "de Dl a Dv  de 09:00 a 20:00",
        }
        self.assertEqual(street_price(props, VISITOR, ENTRY, EXIT)["cents"], 330)
        self.assertEqual(street_price(props, Profile("car", "0"), ENTRY, EXIT)["cents"], 110)
        self.assertEqual(
            street_price(props, Profile("goods", "C"), ENTRY, EXIT)["reason"], "vehicleRate"
        )
        self.assertEqual(
            street_price(props, VISITOR, ENTRY, local_time("2026-12-14T11:01"))["reason"],
            "overLimit",
        )
        for day in ("2026-12-25", "2027-01-01", "2028-01-03"):
            q = street_price(props, VISITOR, local_time(day + "T10:00"), local_time(day + "T11:00"))
            self.assertIsNone(q["cents"])
        for a, b in (("08:59", "09:15"), ("20:00", "21:00")):
            q = street_price(
                props, VISITOR, local_time("2026-12-14T" + a), local_time("2026-12-14T" + b)
            )
            self.assertIsNone(q["cents"])
        self.assertIsNone(street_price(props, VISITOR, ENTRY, EXIT, True)["cents"])

    def test_close_at_exit_unparsed_hours_and_known_limit(self):
        park = {
            "hours": "Dies Hores Tots els dies de 07:00 h a 11:00 h",
            "alert": False,
            "height": 190,
            "rotation": True,
            "operator": None,
        }
        self.assertEqual(garage_price(park, VISITOR, ENTRY, EXIT)["reason"], "exitClosed")
        self.assertEqual(garage_price(park, VISITOR, ENTRY, EXIT, 191)["group"], "excluded")
        self.assertIsNone(
            access(schedule("Tots els dies de 00:00 h a 24:00 h excepte agost"), ENTRY)
        )
        self.assertIsNone(schedule("Tots els dies de 13:78 h a 25:00 h"))
        park.update(hours="Dies Hores cada dia permanent")
        self.assertIsNone(garage_price(park, VISITOR, ENTRY, EXIT)["cents"])
        self.assertEqual(garage_price(park, VISITOR, ENTRY, EXIT)["reason"], "noRate")


class CatalogTests(SimulationCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.parks, cls.trace, cls.meta = catalog()

    def test_pinned_inventory_and_separation_of_access_and_ownership(self):
        self.assertEqual(
            self.trace["metrics"],
            {
                "inventory": 555,
                "public": 478,
                "rotation": 70,
                "entries": 3,
                "located": 2,
                "prices": 4,
                "issues": 22,
            },
        )
        self.assertIn("P-93245155714", self.parks)
        self.assertNotIn("P-75990217780", self.parks)
        self.assertTrue(
            all(56798720 in p["tags"] and 56798721 not in p["tags"] for p in self.parks.values())
        )
        self.assertEqual(len({tuple(e["coords"]) for e in self.parks[NORD]["entrances"]}), 2)
        self.assertIsNone(self.parks[CAMBO]["pedestrian"])
        self.assertFalse(self.parks[CAMBO]["entrances"])
        self.assertFalse(self.parks["P-95075101607"]["entrances"][0]["coords"])

    def test_original_reproduces_minimized_extract(self):
        if not blob(self.meta["files"][1]["sha256"]).exists():
            self.skipTest("Falta el original B11 versionado")
        self.assertEqual(extract(CUT), (CUT / "inventario.json").read_bytes())
        raw = self.meta["files"][1]
        self.assertEqual(raw["sha256"], B11["sha256"])
        rows = [normalize(row, ownership_tags=True) for row in json.loads(read_checked(raw))]
        for key, ids in B11["reviewed_ids"].items():
            # Reconstruct the classification crosswalk from the original, not the cached tags.
            matches = sorted(row["id"] for row in rows if ceiling_group(row, "next") == key)
            self.assertEqual(matches, ids)
            for uid in ids:
                self.assertEqual(self.parks[uid]["ceiling_group"], key)

    def test_operator_vehicle_product_and_distinct_hour_price(self):
        for key, price in ((CAMBO, 240), (NORD, 310)):
            park = self.parks[key]
            self.assertEqual(garage_price(park, VISITOR, ENTRY, EXIT)["cents"], price)
            self.assertIsNone(garage_price(park, Profile("goods", "C"), ENTRY, EXIT)["cents"])
            self.assertIsNone(garage_price(park, VISITOR, ENTRY, EXIT, blocked=True)["cents"])
        start = local_time("2026-12-14T23:00")
        end = local_time("2026-12-15T01:00")
        q = garage_price(self.parks[NORD], VISITOR, start, end)
        self.assertEqual((q["minutes"], q["cents"], q["reason"]), (120, 615, "perMinute"))

    def test_review_maintains_both_values_and_generations(self):
        case = f"BCN:{CAMBO}:parking_height_cm"
        with TemporaryDirectory() as d, closing(Ledger(Path(d) / "db")) as db:
            db.sync_parking(self.trace)
            db.sync_parking(self.trace)
            row = db.detail(case)
            h = row["history"][0]
            self.assertEqual(len(row["history"]), 1)
            self.assertEqual([h["issue"][k]["value"] for k in ("left", "right")], [205, 187])
            self.assertIn("Ejemplo", h["issue"]["newest_reference"])
            self.assertEqual(len(h["sources"]), 2)
            self.assertFalse(row["can_ask"])
            db.moderate(case, row["revision"], "take")
            db.moderate(case, db.detail(case)["revision"], "archive", "uncertain")
            changed = copy.deepcopy(self.trace)
            changed.update(version="P-next", observed="2026-12-13", retrieved="2026-12-13T10:00Z")
            db.sync_parking(changed)
            self.assertEqual(db.detail(case)["state"], "archived")
            issue = next(i for i in changed["cases"][CAMBO] if i["issue"] == "parking_height_cm")
            issue["right"]["value"] = 199
            with self.assertRaises(ValueError):
                db.sync_parking(changed)
            changed.update(version="P-new", observed="2026-12-14", retrieved="2026-12-14T10:00Z")
            db.sync_parking(changed)
            row = db.detail(case)
            self.assertEqual((row["state"], row["generation"], len(row["history"])), ("open", 2, 3))
            self.assertIsNone(db.latest())


@unittest.skipUnless(
    (BASE / "tramos.geojson").exists() and blob(json.loads(GRAPH.read_bytes())["sha256"]).exists(),
    "Falta la auditoría",
)
class ComparisonTests(SimulationCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.city = City(BASE)

    def test_combined_search_reports_and_pauses(self):
        body = {
            "version": version(),
            "parking_version": self.city.parking_version,
            "profile": "visitor",
            "badge": "C",
            "start": "2026-12-12T10:00",
            "end": "2026-12-12T11:00",
            "authorized": False,
            "ids": f"{NORD},8999,{CAMBO}",
        }
        with TemporaryDirectory() as d, closing(Ledger(Path(d) / "simulation.db")) as db:
            db.sync_parking(catalog()[1])
            db.sync(BASE)
            self.assertEqual(db.latest()["version"], version())
            self.assertTrue(db.detail(f"BCN:{CAMBO}:parking_rate")["present"])
            results = self.city.compare(db, body)
            self.assertEqual(results["8999"]["state"], "conflict")
            self.assertEqual(results["8999"]["group"], "excluded")
            self.assertEqual(results[CAMBO]["cents"], 240)
            self.assertEqual(results[NORD]["cents"], 310)
            for change in (
                {"parking_version": "stale"},
                {"version": "bad"},
                {"ids": "P-foo"},
                {"height": "-1"},
                {"deliveryCar": "true"},
                {"ids": ",".join(["19"] * 181)},
            ):
                with self.assertRaises(ValueError):
                    self.city.compare(db, body | change)
            with self.assertRaises(ValueError):
                self.city.compare(db, body, True)
            delivery = body | {"profile": "delivery", "authorized": True}
            self.assertFalse(self.city.compare(db, delivery)["8999"]["needs_loading"])
            self.assertIsNone(self.city.compare(db, delivery)[NORD]["cents"])
            self.assertEqual(
                self.city.compare(db, delivery | {"deliveryCar": "yes"})[NORD]["cents"], 310
            )
            c = Community(db)
            self.assertEqual(c.places(NORD)[0]["segment"], NORD)
            token = c.report(
                "actor", {"segment": NORD, "kind": "tariff", "stationary": True, "side": "unknown"}
            )
            q = self.city.compare(db, body)[NORD]
            self.assertIsNone(q["cents"])
            self.assertEqual(q["alerts"][0]["kind"], "tariff")
            c.withdraw("actor", token)
            self.assertEqual(self.city.compare(db, body)[NORD]["cents"], 310)
            db.set_area(self.city.parks[NORD]["area"], False, "incident")
            self.assertNotIn(NORD, self.city.compare(db, body))
            self.assertEqual(len(self.city.map_data["areas"]), 73)

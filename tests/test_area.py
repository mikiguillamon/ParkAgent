"""Public price evidence, with no operator overlay or business records."""

import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.app.planner import City, local_time
from services.app.prices import street_price
from services.ingestion.area import EVIDENCE, SOURCES, read_evidence, validate_tables
from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import catalog, operator_bytes
from services.review.community import Community
from services.review.store import Ledger
from services.rules.model import Profile

BASE = ROOT / "Data/derived/BCN" / version()[:12]


class OrdinaryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        temp = Path(cls.enterClassContext(TemporaryDirectory()))
        with patch("services.ingestion.parking.operator_bytes", return_value=operator_bytes(temp)):
            cls.city = City(BASE)
            cls.parking = catalog()[1]
        cls.body = {
            "version": cls.city.version,
            "parking_version": cls.city.parking_version,
            "start": "2026-12-14T10:00",
            "end": "2026-12-14T11:00",
            "badge": "C",
            "profile": "visitor",
            "authorized": False,
        }

    def quote(self, uid="19", badge="C", start="10:00", end="11:00", day="2026-12-14", **changes):
        return street_price(
            self.city.addresses[uid] | changes,
            Profile("car", badge),
            local_time(day + "T" + start),
            local_time(day + "T" + end),
        )

    def test_exact_ordinary_matrix_and_special_zero(self):
        for uid, rates in {
            "7": [125, 250, 325, 350, 375],
            "4934": [115, 225, 300, 325, 350],
            "770": [150, 300, 375, 400, 425],
            "19": [150, 300, 375, 400, 425],
            "434": [140, 275, 350, 375, 400],
        }.items():
            for badge, expected in zip(("0", "ECO", "C", "B", "none"), rates, strict=True):
                with self.subTest(uid=uid, badge=badge):
                    q = self.quote(uid, badge)
                    self.assertEqual(q["cents"], expected)
                    self.assertEqual(q["source"], "OF312")
                    self.assertEqual(q["url"], SOURCES["OF312"]["url"])
                    self.assertEqual(q["published"], "2026-02-02")
                    if badge != "0":
                        self.assertEqual(q["base_cents"] + q["extra_cents"], expected)
                    else:
                        self.assertTrue(q["special_zero"])

    def test_rounding_down_once_limits_and_minute_boundaries(self):
        self.assertEqual(self.quote("7", end="10:30")["cents"], 160)
        self.assertEqual(self.quote(end="10:31")["cents"], 190)
        self.assertEqual(self.quote(end="10:02")["reason"], "shortStay")
        self.assertEqual(self.quote(end="10:03")["cents"], 15)
        for uid in ("7", "770"):
            self.assertEqual(self.quote(uid, end="11:01")["reason"], "overLimit")
        self.assertEqual(self.quote(end="12:00")["cents"], 750)
        self.assertEqual(self.quote(end="12:01")["reason"], "overLimit")
        self.assertEqual(self.quote(start="19:30", end="20:00")["cents"], 185)
        self.assertEqual(self.quote(start="19:30", end="20:01")["reason"], "partial")
        self.assertEqual(self.quote(start="07:59", end="08:05")["windows"], ["08:00–20:00"])
        self.assertIsNone(self.quote("7", day="2026-12-12")["cents"])

    def test_holiday_exceptions_and_evidence_time(self):
        for day in ("2026-05-25", "2026-09-24", "2026-12-25", "2027-05-17", "2027-09-24"):
            self.assertEqual(self.quote(day=day)["reason"], "holiday")
            self.assertEqual(self.quote("4934", day=day)["cents"], 300)
        self.assertEqual(self.quote(day="2028-01-03")["reason"], "calendar")
        self.assertEqual(self.quote(day="2026-01-12")["reason"], "beforeRate")
        self.assertEqual(self.quote(day="2027-01-11")["cents"], 375)
        for day in ("2026-03-29", "2026-10-25"):
            self.assertIsNone(self.quote("4934", day=day, start="01:30", end="03:30")["cents"])

    def test_unknown_mapping_and_any_uncovered_time_fail_closed(self):
        for change in (
            {"ID_TARIFA": "46"},
            {"tarifa": "A"},
            {"tarifa1": None},
            {"ID_TARIFA1": "0"},
            {"ID_HORARIO": "12"},
            {"ID_HORARIO1": "12"},
            {"horario": "de Dl a Dv de 09:00 a 17:00"},
            {"horario1": None},
            {"incidencias": "work_intersection"},
        ):
            self.assertIsNone(self.quote(**change)["cents"])
        q = street_price(
            self.city.addresses["19"],
            Profile("car", "C"),
            local_time("2026-12-14T19:00"),
            local_time("2026-12-15T08:30"),
        )
        self.assertEqual(q["reason"], "partial")
        self.assertIsNone(q["cents"])
        self.assertEqual(self.quote("8999")["reason"], "reserved")

    def test_price_never_confers_permission_and_is_suspended_by_report(self):
        with TemporaryDirectory() as root, closing(Ledger(Path(root) / "simulation.sqlite3")) as db:
            db.sync(BASE, paired_parking=self.parking)

            def compare(**changes):
                return self.city.compare(
                    db, self.body | {"ids": "19,7,P-93308083222,8999"} | changes
                )

            result = compare()
            self.assertEqual(result["19"]["cents"], 375)
            self.assertEqual(result["7"]["cents"], 325)
            self.assertEqual(result["P-93308083222"]["reason"], "unassignedRate")
            self.assertIsNone(result["P-93308083222"]["cents"])
            self.assertIsNone(result["8999"]["cents"])
            stay = self.city.stay(db, self.body | {"segment": "19"})
            self.assertEqual(stay["status"], "unknown")
            self.assertIsNone(stay["estimated_cost_cents"])
            self.assertIsNone(compare(profile="delivery")["19"]["cents"])
            self.assertEqual(compare(profile="delivery", deliveryCar="yes")["19"]["cents"], 375)
            community = Community(db)
            token = community.report(
                "actor", {"segment": "19", "stationary": True, "side": "even", "kind": "tariff"}
            )
            self.assertIsNone(compare()["19"]["cents"])
            self.assertEqual(compare()["7"]["cents"], 325)
            community.withdraw("actor", token)
            self.assertEqual(compare()["19"]["cents"], 375)

    def test_disputed_season_stays_unknown_across_archive_and_new_cut(self):
        with TemporaryDirectory() as root, closing(Ledger(Path(root) / "simulation.sqlite3")) as db:
            db.sync(BASE, paired_parking=self.parking)
            key = "BCN:19050:season_area"
            h = db.detail(key)["history"][0]
            self.assertEqual(h["issue"]["left"]["record_id"], "19050")
            self.assertIn("AZL", h["issue"]["left"]["value"])
            self.assertIn("VM", h["issue"]["right"]["value"])
            self.assertEqual(h["issue"]["newest_reference"], "B01")
            self.assertIsNone(h["sources"]["B01"]["effective_at"])
            self.assertEqual(h["sources"]["BCN41187"]["effective_at"], "2026-10-01")
            eco = db.detail("BCN:AREA-VM:episode_eco")
            self.assertEqual(eco["history"][0]["issue"]["newest_reference"], "AREA-VM")
            self.assertFalse(eco["can_ask"])
            db.moderate(key, db.detail(key)["revision"], "take")
            db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
            q = self.city.compare(db, self.body | {"ids": "19050"})["19050"]
            self.assertIsNone(q["cents"])
            self.assertEqual(q["reason"], "season")
            root = Path(root)
            for name in ("tramos.geojson", "discrepancias.json", "metricas.json"):
                doc = json.loads((BASE / name).read_bytes())
                doc["version"] = "next"
                if "sources" in doc:
                    doc["sources"]["B08"]["retrieved_at"] = "2026-12-14T16:00:00+00:00"
                (root / name).write_text(json.dumps(doc))
            db.sync(root)
            row = db.detail(key)
            self.assertEqual(
                (row["state"], row["generation"], len(row["history"])), ("archived", 1, 2)
            )
            self.assertTrue(db.holds("19050", "next"))

    def test_content_and_both_lookup_tables_are_pinned(self):
        with TemporaryDirectory() as root:
            changed = Path(root) / "of-312.json"
            changed.write_bytes(EVIDENCE.read_bytes().replace(b"250", b"240"))
            with self.assertRaises(ValueError):
                read_evidence(changed)
        for key in ("B03", "B02"):
            with self.assertRaisesRegex(ValueError, key):
                validate_tables(self.city.sources | {key: {"csv_sha256": "new"}})

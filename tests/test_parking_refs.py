"""Spending references only. No local operators and no writes to the live review."""

import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.app.planner import local_time
from services.app.prices import garage_budget, garage_price
from services.ingestion.parking import CUT, catalog, operator_bytes
from services.ingestion.parking_refs import EVIDENCE, ceiling_group, read_evidence
from services.review.store import Ledger
from services.rules.model import Profile

NORD = "P-93308083222"
COMPANYS = "P-93245161339"
CASPE = "P-99400388878"


class BudgetTests(TestCase):
    @classmethod
    def setUpClass(cls):
        blank = Path(cls.enterClassContext(TemporaryDirectory()))
        with patch("services.ingestion.parking.operator_bytes", return_value=operator_bytes(blank)):
            cls.parks, cls.trace, cls.meta = catalog()

    def budget(
        self,
        uid,
        start="2026-12-14T10:00",
        end="2026-12-14T11:00",
        vehicle="car",
        height=None,
        blocked=False,
        **changes,
    ):
        a, b = local_time(start), local_time(end)
        p = self.parks[uid] | changes
        quote = garage_price(p, Profile(vehicle, "C"), a, b, height, blocked)
        self.assertIsNone(quote["cents"])
        ref = garage_budget(p, quote, a, b)
        self.assertIsNone(quote["cents"])
        return ref

    def test_entire_open_inventory_separates_specific_and_city_context(self):
        for end, city in (("11:00", 416), ("12:00", 415)):
            refs = Counter(
                (self.budget(uid, end="2026-12-14T" + end) or {}).get("kind") for uid in self.parks
            )
            self.assertEqual(
                refs, {"ceiling": 33, "record": 26, "city": city, None: 478 - city - 59}
            )
        self.assertEqual(self.budget(NORD)["amount"], 401)
        self.assertEqual(self.budget("P-93245161954")["group"], "SABA Catedral")
        self.assertEqual(self.budget(COMPANYS)["amount"], 306)
        self.assertEqual(self.budget(COMPANYS, end="2026-12-14T12:00")["amount"], 612)
        self.assertEqual(self.budget(CASPE), {"kind": "city", "low": 350, "high": 410})
        self.assertEqual(
            self.budget(CASPE, end="2026-12-14T10:31"), {"kind": "city", "low": 180, "high": 212}
        )
        self.assertEqual(self.budget(CASPE, end="2026-12-14T14:00")["high"], 1640)

    def test_closed_reported_wrong_vehicle_overnight_and_long_are_suppressed(self):
        for changes in (
            {"alert": True},
            {"conflicts": ["location"]},
            {"height": 500},
            {"vehicle": "goods"},
            {"blocked": True},
            {"end": "2026-12-14T14:01"},
            {"start": "2026-12-14T23:30", "end": "2026-12-15T00:30"},
            {"hours": "Dies Hores Tots els dies de 07:00 h a 11:00 h"},
            {"hours": "Dies Hores Tots els dies de 10:30 h a 20:00 h"},
            {"hours": ""},
        ):
            with self.subTest(changes=changes):
                self.assertIsNone(self.budget(NORD, **changes))
        self.assertIsNone(self.budget(CASPE, blocked=True))
        self.assertIsNone(self.budget(CASPE, vehicle="goods"))

    def test_single_tag_requires_the_reviewed_id_amount_unit_and_date(self):
        p = self.parks[COMPANYS]
        for changes in (
            {"rates": {}},
            {"rates": {"other": next(iter(p["rates"].values()))}},
            {"rates": p["rates"] | {"other": "second"}},
            {"rates": {"36795831": "0,050976 euros en fraccions d'2 minuts"}},
            {"rates": {"36795831": "0,050977 euros en fraccions d'1 minut"}},
            {"modified": "2015-02-23"},
            {"modified": "2026-12-15"},
            {"modified": "?"},
            {"rotation": False},
        ):
            self.assertEqual(self.budget(COMPANYS, **changes)["kind"], "city")
        self.assertEqual(self.budget("P-92086029366")["kind"], "city")

    def test_ceiling_requires_the_reviewed_entity_and_period(self):
        p = self.parks[NORD]
        self.assertIsNone(ceiling_group(p, "another-cut"))
        tagged = p | {"tags": p["tags"] + [27793745, 40196907]}
        self.assertEqual(ceiling_group(tagged, "another-cut"), "BSM")
        self.assertIsNone(ceiling_group(tagged | {"id": "P-1"}, "another-cut"))
        self.assertIsNone(ceiling_group(tagged | {"owner": None}, "another-cut"))
        for day in ("2026-08-31", "2027-03-01"):
            self.assertNotEqual(
                self.budget(NORD, day + "T10:00", day + "T11:00")["kind"], "ceiling"
            )
        self.assertEqual(
            self.budget(NORD, "2026-09-01T10:00", "2026-09-01T11:00")["kind"], "ceiling"
        )
        with TemporaryDirectory() as work:
            path = Path(work) / "changed.json"
            path.write_bytes(EVIDENCE.read_bytes().replace(b"0.066776", b"0.066778"))
            with self.assertRaises(ValueError):
                read_evidence(path)

    def test_new_cuts_preserve_the_profile_question_and_history(self):
        key = "BCN:" + COMPANYS + ":parking_profile"
        with TemporaryDirectory() as work, closing(Ledger(Path(work) / "simulation.sqlite3")) as db:
            db.sync_parking(self.trace)
            rows = json.loads((CUT / "inventario.json").read_bytes())
            sample = next(p for p in rows if p["id"] == COMPANYS)
            for day in (13, 14, 15):
                if day == 15:
                    sample["rates"]["36795831"] = "0,052000 euros en fraccions d'1 minut"
                folder = Path(work) / f"2026-12-{day}"
                folder.mkdir()
                file = self.meta["files"][-1] | {
                    "retrieved_at": folder.name + "T10:00:00Z",
                    "sha256": str(day) * 32,
                }
                (folder / "b11.json").write_text(
                    json.dumps(self.meta | {"files": [file], "schema": 2})
                )
                (folder / "inventario.json").write_text(json.dumps(rows))
                parks, trace, _ = catalog(folder)
                self.assertIsNone(parks[NORD]["ceiling_group"])
                db.sync_parking(trace)
                entry = db.detail(key)
                self.assertEqual(len(entry["history"]), day - 12)
                self.assertEqual(entry["generation"], 2 if day == 15 else 1)
                issue = entry["history"][0]["issue"]
                self.assertIsNone(issue["newest_reference"])
                self.assertIn("70309080", issue["left"]["record_id"])
                self.assertIn("36795831", issue["right"]["record_id"])
                if day == 13:
                    db.moderate(key, entry["revision"], "take")
                    db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
                if day == 14:
                    self.assertEqual(entry["state"], "archived")
            self.assertNotEqual(entry["state"], "archived")

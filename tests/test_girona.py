"""Contrasts of the city's own split schedules and OF art. 6, effective 2026."""

from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from services.app.planner import local_time
from services.regional import snapshot
from services.regional.catalog import read_catalog
from services.regional.girona import scenarios
from services.regional.review import quarantine
from services.review.store import Ledger


class GironaTests(TestCase):
    def plan(self, a, b):
        result = scenarios(local_time(a), local_time(b), today=date(2026, 12, 12))
        self.assertIsNone(result["cents"])
        self.assertEqual(result["use"], "unknown")
        return result

    def test_different_published_clocks_and_calendar(self):
        for day in ("2026-07-25", "2026-10-29", "2026-12-13"):
            plans = self.plan(day + "T10:00", day + "T11:00")["regimes"]
            self.assertEqual(len(plans), 4)
            self.assertTrue(all(v["fee_cents"] == 0 for v in plans.values()))
        plans = self.plan("2026-09-24T10:00", "2026-09-24T11:00")["regimes"]
        self.assertTrue(all(v["fee_cents"] == 120 for v in plans.values()))
        sat = self.plan("2026-12-12T16:00", "2026-12-12T17:00")["regimes"]
        self.assertEqual(
            {k: v["fee_cents"] for k, v in sat.items()},
            {"blue": 120, "blue_narcis": 0, "green_pedreres": 0, "green_guell": 120},
        )
        for year, cause in ((2027, "review"), (2028, "calendar")):
            self.assertEqual(
                self.plan(f"{year}-01-01T10:00", f"{year}-01-01T11:00")["reason"], cause
            )

    def test_nonresident_minimum_limits_and_no_restart(self):
        one = self.plan("2026-12-14T09:29", "2026-12-14T09:31")["regimes"]
        self.assertEqual(one["blue"]["fee_cents"], 35)
        self.assertEqual(one["green_pedreres"]["fee_cents"], 40)
        split = self.plan("2026-12-14T12:30", "2026-12-14T16:15")["regimes"]
        self.assertIsNone(split["blue"]["fee_cents"])
        self.assertEqual(split["blue"]["regulated_minutes"], 45)
        self.assertEqual(split["blue_narcis"]["fee_cents"], 60)
        at_limit = self.plan("2026-12-14T10:00", "2026-12-14T12:00")["regimes"]
        self.assertEqual(at_limit["blue"]["fee_cents"], 240)
        over = self.plan("2026-12-14T10:00", "2026-12-14T12:01")["regimes"]
        self.assertEqual(over["blue"]["reason"], "limit")
        self.assertEqual(self.plan("2026-12-14T10:00", "2026-12-17T10:01")["reason"], "duration")

    def test_public_lot_with_assignment_needs_an_independent_case(self):
        g = snapshot()["cities"][1]
        self.assertEqual(g["restricted"], ["43975"])
        b = read_catalog()[0]
        with TemporaryDirectory() as work, closing(Ledger(Path(work) / "simulation.sqlite3")) as db:
            key = "GIR:43975:lot_scope"
            candidate = b | {"retrieved_at": "2026-12-13T10:00:00+00:00"}
            quarantine(db, b, candidate)
            quarantine(db, b, candidate)
            case = db.detail(key)
            self.assertEqual(len(case["history"]), 1)
            self.assertIn("CEDIT", case["history"][0]["issue"]["right"]["value"])
            without = [p for p in b["places"] if p["id"] != "43975"]
            quarantine(db, b, b | {"places": without, "retrieved_at": "2026-12-14T10:00:00+00:00"})
            self.assertFalse(db.detail(key)["present"])
            quarantine(db, b, b | {"retrieved_at": "2026-12-15T10:00:00+00:00"})
            self.assertEqual(db.detail(key)["generation"], 2)

import json
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from services.ingestion.fetch import PIN, ROOT, blob, version
from services.review.store import Ledger

BASE = ROOT / "Data/derived/BCN" / version()[:12]
ROADS = PIN.with_name("callejero.json")


class PlanningTests(unittest.TestCase):
    def test_dst_gaps_and_folds_are_not_silently_adjusted(self):
        from services.app.planner import local_time

        for invalid in ("2026-03-29T02:30", "2026-10-25T02:30", "2026-12-01T04:30Z", "tomorrow"):
            with self.assertRaises(ValueError):
                local_time(invalid)
        self.assertEqual(local_time("2026-07-14T11:00").utcoffset().total_seconds(), 7200)

    def test_simulations_cover_the_stay_and_check_permissions(self):
        from services.app.planner import simulate

        body = {
            "start": "2026-12-15T08:00",
            "end": "2026-12-15T08:30",
            "profile": "visitor",
            "badge": "C",
            "authorized": False,
            "example": "dum",
        }
        self.assertEqual(simulate(body)["status"], "prohibited")
        body.update(profile="delivery")
        self.assertEqual(simulate(body)["status"], "prohibited")
        body.update(authorized=True)
        self.assertEqual(simulate(body)["status"], "conditional")
        body.update(end="2026-12-15T08:31")
        self.assertEqual(simulate(body)["status"], "prohibited")
        body.update(start="2026-12-14T13:30", end="2026-12-14T16:30", example="pago")
        decision = simulate(body)
        self.assertEqual(decision["estimated_cost_cents"], 240)
        self.assertEqual(len(decision["intervals"]), 3)
        self.assertTrue(decision["synthetic"])
        for invalid in (
            {"example": "8999"},
            {"authorized": "yes"},
            {"profile": "guest"},
            {"end": body["start"]},
        ):
            with self.assertRaises(ValueError):
                simulate({**body, **invalid})

    def test_order_and_exceptions_in_documentary_windows(self):
        from services.app.planner import local_time, observed_windows

        start = local_time("2026-12-12T10:00")
        end = local_time("2026-12-12T11:00")
        self.assertEqual(observed_windows("de Dl a Dv de 08:00 a 20:00", start, end), [])
        windows = observed_windows("de Dl a Ds de 08:00 a 20:00", start, end)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0][0], "2026-12-12T08:00")
        self.assertIsNone(observed_windows("de Dl a Ds de 08:00 a 20:000", start, end))
        self.assertIsNone(observed_windows("de Dl a Ds de 08:00 a 20:00 festius", start, end))


@unittest.skipUnless(
    (BASE / "discrepancias.json").exists()
    and blob(json.loads(ROADS.read_bytes())["sha256"]).exists(),
    "Hace falta la auditoría y el callejero local",
)
class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from services.app.planner import City

        cls.city = City(BASE)

    def test_roads_and_segments_are_in_the_same_system(self):
        data = self.city.map_data
        self.assertEqual(len(data["roads"]), 14831)
        self.assertGreater(len(data["blocks"]), 1000)
        self.assertEqual(len(data["segments"]), 10469)
        self.assertEqual(len({s["area"] for s in data["segments"]}), 67)
        segments = {s["id"]: s for s in data["segments"]}
        self.assertNotIn("8448", segments)
        self.assertNotIn("11591", segments)
        self.assertEqual(segments["8999"]["zone"], "DUM")
        self.assertLess(abs(segments["8999"]["lines"][0][0][0] - 337), 5)
        self.assertTrue(any("Pau Claris" in r[0] for r in data["roads"]))

    def test_unverified_warnings_follow_withdrawal_without_exposing_participants(self):
        from services.review.community import Community

        with TemporaryDirectory() as d, closing(Ledger(Path(d) / "db")) as ledger:
            ledger.sync(BASE)
            body = {
                "start": "2026-12-12T10:00",
                "end": "2026-12-12T11:00",
                "profile": "visitor",
                "authorized": False,
                "badge": "C",
                "segment": "8999",
                "version": version(),
                "ids": "8999",
            }
            community = Community(ledger)
            token = community.report(
                "actor",
                {"segment": "8999", "stationary": True, "side": "even", "kind": "temporary"},
            )
            result = self.city.stay(ledger, body)
            self.assertEqual(result["status"], "unknown")
            self.assertEqual(len(result["alerts"]), 1)
            self.assertEqual(set(result["alerts"][0]), {"kind", "date"})
            self.assertEqual(result["alerts"][0]["kind"], "temporary")
            self.assertTrue(self.city.preview(ledger, body)["8999"]["alert"])
            community.withdraw("actor", token)
            self.assertEqual(self.city.stay(ledger, body)["alerts"], [])
            self.assertNotIn("alert", self.city.preview(ledger, body)["8999"])

    def test_queries_are_versioned_and_disabled_neighborhoods_are_not_candidates(self):
        with TemporaryDirectory() as d, closing(Ledger(Path(d) / "db")) as ledger:
            ledger.sync(BASE)
            body = {
                "start": "2026-12-12T10:00",
                "end": "2026-12-12T11:00",
                "profile": "visitor",
                "authorized": False,
                "badge": "C",
                "segment": "8999",
                "version": version(),
            }
            result = self.city.stay(ledger, body)
            self.assertEqual(result["status"], "unknown")
            self.assertIsNone(result["estimated_cost_cents"])
            self.assertFalse(result["synthetic"])
            self.assertEqual([len(x["windows"]) for x in result["schedules"]], [0, 1])
            self.assertEqual(result["schedules"][1]["reference"], "2026-12-11")
            self.assertEqual(result["issues"][0]["newest_reference"], "B08")
            self.assertEqual(
                self.city.stay(ledger, {**body, "segment": "000000"})["status"], "out_of_coverage"
            )
            with self.assertRaises(ValueError):
                self.city.stay(ledger, {**body, "version": "stale"})
            area = "la Dreta de l'Eixample"
            ledger.set_area(area, False, "coverage")
            self.assertIn(area, ledger.operations()["paused"])
            self.assertEqual(self.city.stay(ledger, body)["status"], "out_of_coverage")
            self.assertIn("AREA_PAUSED", ledger.holds("8999", version()))
            ledger.set_area(area, True, "reviewed")
            self.assertEqual(len(ledger.operations()["history"]), 2)
            self.assertNotIn(area, ledger.operations()["paused"])
            self.assertEqual(self.city.stay(ledger, body)["status"], "unknown")
            with self.assertRaises(ValueError):
                ledger.set_area("wrong", False, "coverage")

    def test_browser_api_serves_local_map_and_rejects_mixed_versions(self):
        from http.client import HTTPConnection
        from threading import Thread

        from services.review.web import make_server

        with TemporaryDirectory() as d:
            db = Path(d) / "db"
            with closing(Ledger(db)) as ledger:
                ledger.sync(BASE)
            with make_server(db, 0) as server:
                server.city = self.city
                t = Thread(target=server.serve_forever, daemon=True)
                t.start()
                try:

                    def call(path, payload=None):
                        with closing(
                            HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                        ) as conn:
                            if payload is None:
                                conn.request("GET", path)
                            else:
                                conn.request(
                                    "POST",
                                    path,
                                    json.dumps(payload),
                                    {
                                        "Content-Type": "application/json",
                                        "Origin": f"http://127.0.0.1:{server.server_port}",
                                    },
                                )
                            response = conn.getresponse()
                            return response.status, response.read()

                    code, compressed = call("/api/city")
                    self.assertEqual(code, 200)
                    self.assertEqual(compressed, self.city.compressed)
                    body = {
                        "start": "2026-12-12T10:00",
                        "end": "2026-12-12T11:00",
                        "profile": "visitor",
                        "authorized": False,
                        "badge": "C",
                        "segment": "8999",
                        "version": version(),
                    }
                    code, raw = call("/api/stay", body)
                    self.assertEqual((code, json.loads(raw)["status"]), (200, "unknown"))
                    preview = {**body, "ids": "8999,000000"}
                    code, raw = call("/api/preview", preview)
                    self.assertEqual(code, 200)
                    self.assertEqual(
                        json.loads(raw), {"8999": {"state": "conflict", "needs_loading": True}}
                    )
                    code, raw = call(
                        "/api/preview",
                        {
                            **preview,
                            "profile": "delivery",
                            "authorized": True,
                            "end": "2026-12-12T23:00",
                        },
                    )
                    self.assertFalse(json.loads(raw)["8999"]["needs_loading"])
                    self.assertEqual(call("/api/preview", {**preview, "version": "wrong"})[0], 400)
                    self.assertEqual(
                        call("/api/preview", {**preview, "ids": ",".join(["8999"] * 61)})[0], 400
                    )
                    self.assertEqual(call("/api/stay", {**body, "version": "wrong"})[0], 400)
                    for path in (
                        "/",
                        "/revision",
                        "/operaciones",
                        "/comunidad",
                        "/app.js",
                        "/manifest.webmanifest",
                        "/api/operations",
                    ):
                        self.assertEqual(call(path)[0], 200, path)
                    pause = {
                        "area": "la Dreta de l'Eixample",
                        "enabled": False,
                        "reason": "incident",
                    }
                    self.assertEqual(call("/api/area", pause)[0], 200)
                    self.assertEqual(json.loads(call("/api/preview", preview)[1]), {})
                    self.assertTrue(json.loads(call("/api/stay", body)[1])["paused"])
                finally:
                    server.shutdown()
                    t.join()

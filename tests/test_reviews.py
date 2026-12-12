import unittest


class ScheduleTests(unittest.TestCase):
    def test_selects_an_actual_day_of_difference_without_accepting_bad_minutes(self):
        from services.review.schedules import compare

        regular = "de Dl a Dv de 08:00 a 20:00"
        saturday = compare(regular, regular + ", Ds 08:00 a 14:00")
        self.assertEqual(
            (saturday["day"], saturday["left"], saturday["right"]), ("sábado", [], ["08:00–14:00"])
        )
        split = compare(regular, "de Dl a Dv de 07:00 a 08:00 i de 10:00 a 16:00")
        self.assertEqual(split["right"], ["07:00–08:00", "10:00–16:00"])
        for a, b, kind in [
            (regular, regular + "0", "format"),
            (regular, regular.replace("20:00", "17:000"), "tentative"),
            (regular, regular + " festius", "unknown"),
            (regular, "de Dl a Dv de 12:00 a 11:00", "unknown"),
        ]:
            self.assertEqual(compare(a, b)["kind"], kind)
        self.assertIsNone(compare(regular, regular + "0")["day"])


import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory


class AuditPageTests(unittest.TestCase):
    def test_current_template_preserves_embedded_snapshot_and_standalone_file(self):
        from services.review.web import audit_page

        payload = b'{"value":"\\u003c/bar>","marker":"/*REVIEW_SERVER*/false"}'
        original = b"old template\nconst data=" + payload + b";\n"
        with TemporaryDirectory() as work:
            for name in ("mapa.html", "discrepancias.html"):
                file = Path(work) / name
                file.write_bytes(original)
                rendered = audit_page(file)
                self.assertIn(b"\nconst data=" + payload + b";\n", rendered)
                self.assertNotIn(b"old template", rendered)
                self.assertEqual(rendered.count(b"/*REVIEW_SERVER*/false"), 1)
                self.assertEqual(file.read_bytes(), original)
                file.write_bytes(b"legacy export")
                self.assertEqual(audit_page(file), b"legacy export")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        from services.review.store import Ledger

        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = datetime(2026, 12, 12, 15, tzinfo=UTC)
        self.db = Ledger(self.root / "desk.db", lambda: self.now)
        self.addCleanup(self.db.close)
        self.key = "BCN:8999:dum_text"
        self.base = self.cut(1)
        self.db.sync(self.base)

    def cut(self, n, *, until="20:00", absent=False, position=2.1):
        day = f"2026-12-{n:02}"
        version = f"{n:064x}"
        base = self.root / str(n)
        base.mkdir()
        sources = {
            s: {
                "name": s,
                "publisher": "Ajuntament",
                "reference": day,
                "reference_kind": "Día observado",
                "sha256": str(n) * 64,
                "retrieved_at": day + "T08:00:00+00:00",
                "effective_at": None,
            }
            for s in ("B08", "B02")
        }
        issue = {
            "issue": "dum_text",
            "field": "Horario",
            "left": {"record_id": "26", "source": "B02", "value": "de Dl a Dv de 08:00 a 20:00"},
            "right": {
                "record_id": "1429",
                "source": "B08",
                "value": f"de Dl a Ds de 08:00 a {until}",
            },
            "newest_reference": "B08",
            "newest_effective": None,
        }
        features = [
            {
                "properties": {
                    "ID_TRAM": seg,
                    "barrio": "Dreta",
                    "ADREÇA": address,
                    "incidencias": "dum_text" if seg == "8999" and not absent else "",
                },
                "geometry": {"coordinates": [[[position, 41.4], [2.12, 41.39]]]},
            }
            for seg, address in (("8999", "1429.- PAU CLARIS, 166"), ("101", "DIPUTACIÓ, 3"))
        ]
        for name, value in (
            ("tramos.geojson", {"features": features}),
            (
                "discrepancias.json",
                {"sources": sources, "cases": {} if absent else {"8999": [issue]}},
            ),
            (
                "metricas.json",
                {"history": [{"ids": 2}], "issues_by_id": {} if absent else {"dum_text": 1}},
            ),
        ):
            (base / name).write_text(json.dumps({**value, "version": version}))
        return base

    def current(self):
        return self.db.detail(self.key)

    def act(self, action, reason=""):
        self.db.moderate(self.key, self.current()["revision"], action, reason)

    def test_exact_repeat_is_idempotent_and_same_content_preserves_review(self):
        self.act("take")
        self.act("archive", "right")
        first = self.current()
        self.db.sync(self.base)
        self.assertEqual(self.current(), first)
        self.db.sync(self.cut(2))
        case = self.current()
        self.assertEqual(case["state"], "archived")
        self.assertEqual(len(case["history"]), 2)
        self.assertEqual(case["history"][0]["sources"]["B08"]["reference"], "2026-12-02")
        self.assertEqual(case["history"][1]["sources"]["B08"]["reference"], "2026-12-01")
        self.assertEqual(case["generation"], 1)

    def test_changed_evidence_reopens_without_losing_decision_or_old_value(self):
        self.act("take")
        self.act("archive", "left")
        self.db.sync(self.cut(3, until="18:00"))
        case = self.current()
        self.assertEqual((case["generation"], case["state"]), (2, "open"))
        self.assertTrue(case["history"][1]["issue"]["right"]["value"].endswith("20:00"))
        self.assertIn("left", [e["reason"] for e in case["events"]])
        self.assertEqual(case["question"]["day"], "lunes")
        self.db.sync(self.cut(4, until="18:00", position=2.2))
        self.assertEqual(self.current()["generation"], 3)

    def test_absence_suspends_requests_then_return_revives_same_id(self):
        self.act("request")
        self.db.sync(self.cut(2, absent=True))
        self.assertFalse(self.current()["present"])
        self.assertNotEqual(self.current()["state"], "archived")
        with self.assertRaises(ValueError):
            self.act("request")
        self.db.sync(self.cut(3))
        self.assertEqual(self.current()["state"], "open")
        self.assertEqual(len(self.db.queue()), 1)
        self.assertEqual(self.current()["generation"], 2)

    def test_stale_snapshot_and_partial_versions_do_not_mutate_queue(self):
        self.db.sync(self.cut(5))
        before = self.current()
        with self.assertRaises(ValueError):
            self.db.sync(self.cut(4))
        corrupt = self.cut(6)
        f = corrupt / "discrepancias.json"
        trace = json.loads(f.read_bytes())
        trace["cases"] = {}
        f.write_text(json.dumps(trace))
        with self.assertRaises(ValueError):
            self.db.sync(corrupt)
        self.assertEqual(self.current(), before)

    def test_cannot_bypass_moderation_or_overwrite_a_stale_case(self):
        rev = self.current()["revision"]
        for action in ("archive", "publish"):
            with self.assertRaises(ValueError):
                self.act(action, "right")
        self.act("take")
        with self.assertRaises(ValueError):
            self.db.moderate(self.key, rev, "request")
        with self.assertRaises(ValueError):
            self.act("archive")
        self.act("archive", "right")
        self.now += timedelta(days=31)
        self.assertEqual(self.current()["state"], "open")
        self.assertEqual(self.current()["generation"], 2)

    def test_internal_archive_can_be_reversed_and_requests_expire(self):
        self.act("request")
        self.now += timedelta(days=8)
        self.assertEqual(self.current()["state"], "checking")
        self.act("archive", "uncertain")
        self.act("reopen")
        self.assertEqual(self.current()["state"], "open")

    def community(self):
        from services.review.community import Community

        return Community(self.db)

    def answer(self, actor="A", **updates):
        base = {
            "id": self.key,
            "generation": 1,
            "stationary": True,
            "side": "even",
            "answer": "hours",
            "hours": ["08:00", "14:00"],
        }
        return self.community().answer(actor, {**base, **updates})

    def test_prompts_need_internal_request_matching_place_and_stationary_confirmation(self):
        community = self.community()
        self.assertEqual(community.tasks("A", "8999"), [])
        self.act("request")
        self.assertEqual(community.tasks("A", "Diputació"), [])
        (task,) = community.tasks("A", "8999")
        self.assertEqual(task["day"], "sábado")
        self.assertNotIn("left", task)
        self.assertNotIn("sources", task)
        for invalid in (
            {"stationary": False},
            {"side": "none"},
            {"hours": ["25:00", "26:00"]},
            {"hours": ["11:00", "10:00"]},
            {"answer": "absent", "hours": ["08:00", "14:00"]},
            {"generation": 0},
            {"note": "private"},
        ):
            with self.assertRaises(ValueError):
                self.answer(**invalid)
        self.assertEqual(self.current()["observations"], [])

    def test_same_contributor_cannot_vote_twice_and_two_matching_reports_do_not_resolve(self):
        self.act("request")
        self.answer()
        self.assertEqual(self.community().tasks("A", "8999"), [])
        with self.assertRaises(ValueError):
            self.answer()
        self.answer("B")
        self.assertEqual(self.current()["state"], "checking")
        self.assertEqual(self.current()["signal"], "agreement")
        self.assertFalse(self.current()["can_ask"])
        self.assertEqual(len(self.current()["observations"]), 2)
        with self.assertRaises(ValueError):
            self.answer("C")

    def test_conflict_withdrawal_and_new_generation_isolation(self):
        self.act("request")
        token = self.answer()
        self.answer("B", answer="absent", hours=[])
        self.assertEqual(self.current()["signal"], "conflict")
        with self.assertRaises(ValueError):
            self.community().withdraw("B", token)
        self.community().withdraw("A", token)
        self.assertEqual(self.current()["signal"], "single")
        self.assertEqual(self.community().mine("A"), [])
        self.db.sync(self.cut(2, until="18:00"))
        self.act("request")
        self.assertEqual(self.current()["signal"], "none")
        with self.assertRaises(ValueError):
            self.answer("C")
        self.answer("B", generation=2)
        self.assertEqual(self.current()["signal"], "single")
        self.now += timedelta(days=31)
        self.assertEqual(self.current()["observations"], [])

    def test_opposite_sides_are_not_corroboration_and_temporary_report_is_urgent(self):
        self.act("request")
        self.answer()
        self.answer("B", side="odd")
        self.assertEqual(self.current()["signal"], "different_sides")
        community = self.community()
        self.assertEqual(community.places("diputacio")[0]["segment"], "101")
        report = {"segment": "101", "stationary": True, "kind": "temporary", "side": "odd"}
        for bad in [{"segment": "102"}, {"kind": "other"}, {"stationary": False}]:
            with self.assertRaises(ValueError):
                community.report("A", {**report, **bad})
        community.report("A", report)
        community.report("B", report)
        key = "BCN:101:report:temporary"
        self.assertEqual(self.db.queue()[0]["id"], key)
        self.assertEqual(len(self.db.detail(key)["observations"]), 2)
        self.assertEqual(len(self.db.queue()), 2)
        self.now += timedelta(hours=25)
        self.assertEqual(self.db.detail(key)["observations"], [])
        self.assertEqual(community.mine("B")[0]["id"], self.key)

    def test_new_warning_reopens_archive_and_limits_are_per_participant(self):
        community = self.community()
        report = {"segment": "101", "stationary": True, "kind": "missing", "side": "even"}
        community.report("A", report)
        key = "BCN:101:report:missing"
        self.db.moderate(key, self.db.detail(key)["revision"], "take")
        self.db.moderate(key, self.db.detail(key)["revision"], "archive", "discarded")
        community.report("B", report)
        self.assertEqual(self.db.detail(key)["state"], "open")
        for kind in ("temporary", "tariff", "side", "schedule"):
            community.report("A", {**report, "kind": kind})
        with self.assertRaises(ValueError):
            community.report("A", {**report, "kind": "space"})
        community.report("C", {**report, "kind": "space"})

    def test_unverified_observations_can_only_suspend_a_positive_result(self):
        from services.rules.engine import evaluate
        from services.rules.model import Profile, Rule, Segment, Status, Use

        version = self.db.latest()["version"]
        self.community().report(
            "A", {"segment": "101", "stationary": True, "kind": "temporary", "side": "even"}
        )
        holds = self.db.holds("101", version)
        self.assertEqual(holds, ("BCN:101:report:temporary",))
        self.assertNotEqual(self.db.holds("101", "older"), ())
        for use, expect in [
            (Use.FREE, Status.UNKNOWN),
            (Use.PAID, Status.UNKNOWN),
            (Use.TEMPORARY_BAN, Status.PROHIBITED),
            (Use.BAN, Status.PROHIBITED),
        ]:
            segment = Segment(
                "101",
                version,
                (Rule("source", use, self.now, self.now + timedelta(days=1)),),
                scope_confirmed=True,
                reviewed=True,
                review_holds=holds,
            )
            decision = evaluate(segment, Profile("car"), self.now, self.now + timedelta(minutes=30))
            self.assertEqual(decision.status, expect)
            self.assertIn("PENDING_REVIEW", decision.warnings)
            self.assertIsNone(decision.estimated_cost_cents)

    def test_community_reports_do_not_follow_a_relocated_segment(self):
        community = self.community()
        community.report("A", {"segment": "101", "stationary": True, "kind": "side", "side": "odd"})
        self.db.sync(self.cut(3, position=2.2))
        case = self.db.detail("BCN:101:report:side")
        self.assertEqual(case["signal"], "none")
        self.assertEqual(case["state"], "checking")

    def test_loopback_api_separates_community_and_desk(self):
        from http.client import HTTPConnection
        from threading import Thread

        from services.review.web import make_server

        server = make_server(self.root / "desk.db", 0, community_only=True)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        self.addCleanup(conn.close)
        conn.request("GET", "/comunidad")
        response = conn.getresponse()
        self.assertEqual(response.status, 200)
        cookie = response.getheader("Set-Cookie").split(";")[0]
        response.read()
        for url in (
            "/api/queue",
            "/api/city",
            "/api/compare",
            "/api/option",
            "/api/calculator",
            "/locations.js",
            "/calculator.js",
            "/?shared=test",
        ):
            conn.request("GET", url)
            self.assertEqual(conn.getresponse().status, 403)
        headers = {
            "Cookie": cookie,
            "Content-Type": "application/json",
            "Origin": "https://other.invalid",
        }
        report = json.dumps(
            {"stationary": True, "segment": "101", "kind": "temporary", "side": "even"}
        )
        conn.request("POST", "/api/report", report, headers)
        self.assertEqual(conn.getresponse().status, 403)
        headers["Origin"] = f"http://127.0.0.1:{server.server_port}"
        conn.request("POST", "/api/report", report, headers)
        self.assertEqual(conn.getresponse().status, 200)
        conn.request("GET", "/api/mine", headers=headers)
        receipt = json.loads(conn.getresponse().read())[0]
        self.assertEqual(receipt["id"], "BCN:101:report:temporary")
        self.assertNotIn("participant", receipt)

    def test_decision_is_linked_to_specific_snapshot_and_absence_blocks_preference(self):
        self.act("take")
        self.act("archive", "right")
        self.db.sync(self.cut(2))
        case = self.current()
        event = next(e for e in case["events"] if e["action"] == "archive")
        self.assertEqual(event["version"], case["history"][1]["version"])
        self.db.sync(self.cut(3, absent=True))
        with self.assertRaises(ValueError):
            self.act("archive", "left")

    def test_urgent_reports_cannot_be_silenced_by_manual_reopening(self):
        self.community().report(
            "A", {"segment": "101", "stationary": True, "kind": "temporary", "side": "even"}
        )
        key = "BCN:101:report:temporary"
        for action in ("take", "archive", "reopen"):
            self.db.moderate(key, self.db.detail(key)["revision"], action, "uncertain")
        self.assertEqual(self.db.holds("101", self.db.latest()["version"]), (key,))

    def test_full_snapshot_traces_orphans_and_does_not_replace_known_version(self):
        base = self.cut(2)
        f = base / "discrepancias.json"
        trace = json.loads(f.read_bytes())
        trace["only_in_b08"] = [77]
        f.write_text(json.dumps(trace))
        with self.assertRaises(ValueError):
            self.db.sync(base)
        trace["only_in_b08"] = []
        f.write_text(json.dumps(trace))
        self.db.sync(base)
        trace["cases"]["8999"][0]["right"]["value"] = "other"
        f.write_text(json.dumps(trace))
        with self.assertRaises(ValueError):
            self.db.sync(base)

    def test_simulator_opens_one_question_once_without_polluting_live_history(self):
        from contextlib import closing

        from services.review.__main__ import prepare_demo
        from services.review.store import Ledger

        path = self.root / "simulacion.sqlite3"
        prepare_demo(path, self.base)
        with closing(Ledger(path)) as demo:
            case = demo.detail(self.key)
            self.assertEqual(case["state"], "field")
            self.assertEqual(case["observations"], [])
            demo.moderate(self.key, case["revision"], "take")
            prepare_demo(path, self.base)
            self.assertEqual(demo.detail(self.key)["state"], "checking")
        self.assertEqual(self.current()["state"], "open")

"""Public HTTP contract. All requests use an isolated simulation database."""

import base64
import hashlib
import json
import os
import sqlite3
import unittest
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from services.delivery.server import Production, Staging, application
from services.review.store import Ledger


class ProductionTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.db = Path(work.name) / "simulation.sqlite3"
        self.origin = "https://park.example.invalid"
        self.app = Production(self.db, self.origin)

    def request(self, path, status, body=None, **extra):
        data = json.dumps(body).encode() if body is not None else b""
        env = {
            "PATH_INFO": path,
            "REQUEST_METHOD": "POST" if data else "GET",
            "HTTP_HOST": "park.example.invalid",
            "HTTP_ORIGIN": self.origin,
            "HTTP_COOKIE": "participant=" + "a" * 64,
            "CONTENT_LENGTH": str(len(data)),
            "CONTENT_TYPE": "application/json",
            "wsgi.input": BytesIO(data),
        }

        def start(code, headers):
            self.assertEqual(int(code[:3]), status, path)
            self.response_headers = dict(headers)
            if self.app.public_site:
                self.assertNotIn("Set-Cookie", dict(headers))
                self.assertNotIn("WWW-Authenticate", dict(headers))
                self.assertNotIn("X-Robots-Tag", self.response_headers)

        return b"".join(self.app(env | extra, start))

    def test_internal_routes_are_unavailable_even_with_credentials(self):
        paths = [
            "/senales",
            "/sign.js",
            "/sign.css",
            "/api/sign",
            "/api/sign-ocr",
            "/revision",
            "/operaciones",
            "/comunidad",
            "/version",
            "/discrepancias.html",
            "/mapa.html",
            "/desk.js",
            "/community.js",
            "/operations.js",
            "/api/operations",
            "/api/queue",
            "/api/detail",
            "/api/tasks",
            "/api/places",
            "/api/mine",
            "/api/report",
            "/api/answer",
            "/api/withdraw",
            "/api/decision",
            "/api/area",
            "/api/simulate",
            "/api/preview",
            "/api/future",
            "//revision",
        ]
        for path in paths:
            for body in (None, {}):
                self.request(path, 404, body, HTTP_AUTHORIZATION="Basic abc")
        self.request("/api/city", 404, {})
        self.request("/api/compare", 404)
        self.request("/", 405, REQUEST_METHOD="PUT")
        self.assertFalse(self.db.exists())

    def test_public_regional_read_only_and_installable_assets(self):
        for path in (
            "/choices.js",
            "/parking-labels.js",
            "/reminders.js",
            "/sw.js",
            "/municipios",
            "/municipios.js",
            "/municipios.css",
            "/icon-192.png",
            "/icon-512.png",
        ):
            self.request(path, 200, HTTP_COOKIE="")
        with patch("services.regional.availability.fetch") as download:
            data = json.loads(self.request("/api/municipios", 200))
            self.assertEqual([c["code"] for c in data["cities"]], ["AMB", "GIR", "VGO"])
            self.request("/api/municipios", 200, QUERY_STRING="live=otra")
            self.request("/api/municipios", 404, {})
            download.assert_not_called()
        self.assertFalse(self.db.exists())

    def test_public_page_is_anonymous_and_only_accepts_same_origin(self):
        self.request("/", 403, HTTP_HOST="invalid.example")
        self.request("/", 403, HTTP_HOST="127.0.0.1:8787")
        self.request("/healthz", 503)
        html = self.request("/", 200, HTTP_COOKIE="", QUERY_STRING="vista=interna")
        self.assertIn(b"data-public", html)
        self.assertNotIn(b"data-staging", html)
        self.assertNotIn(b"data-simulation", html)
        for link in (b"/revision", b"/comunidad", b'id="simulate"', b'id="pilot"'):
            self.assertNotIn(link, html)
        for path in ("/text.js", "/common.js", "/app.js", "/manifest.webmanifest"):
            self.request(path, 200, HTTP_COOKIE="")
        params = {
            "start": "2026-12-14T10:00",
            "end": "2026-12-14T11:00",
            "amount": "1.25",
            "fraction": "30",
            "minimum": "0",
            "cap": "",
        }
        for origin in ("", "null", "https://other.invalid"):
            self.request("/api/calculator", 403, params, HTTP_ORIGIN=origin)
        answer = self.request("/api/calculator", 200, params)
        self.assertEqual(json.loads(answer)["cents"], 250)
        self.assertFalse(self.db.exists())

    def test_staging_by_default_requires_login_and_identifies_revision(self):
        key = b"x" * 32
        self.app = Staging(self.db, self.origin, hashlib.sha256(key).hexdigest())
        self.request("/", 401, QUERY_STRING="vista=publica")
        self.request("/version", 401)
        auth = "Basic " + base64.b64encode(b"parkagent:" + key).decode()
        with patch.dict(os.environ, SOURCE_COMMIT="b" * 40):
            self.assertEqual(self.request("/version", 200, HTTP_AUTHORIZATION=auth), b"b" * 40)
        preview = self.request("/", 200, QUERY_STRING="vista=publica", HTTP_AUTHORIZATION=auth)
        self.assertIn(b"data-public", preview)
        self.assertNotIn(b"/revision", preview)
        self.assertIn(b"/revision", self.request("/", 200, HTTP_AUTHORIZATION=auth))

    def test_public_staging_is_read_only_even_with_cached_credentials(self):
        key = b"x" * 32
        self.app = Staging(
            self.db, self.origin, hashlib.sha256(key).hexdigest(), public_preview=True
        )
        auth = "Basic " + base64.b64encode(b"parkagent:" + key).decode()
        for credentials in ("", auth):
            for query in ("", "vista=publica", "vista=interna"):
                page = self.request(
                    "/", 200, HTTP_COOKIE="", QUERY_STRING=query, HTTP_AUTHORIZATION=credentials
                )
                self.assertIn(b"data-public", page)
                self.assertIn(b"data-staging", page)
                self.assertNotIn(b"/revision", page)
                self.assertNotIn(b"data-simulation", page)
                self.assertNotIn("WWW-Authenticate", self.response_headers)
                self.assertNotIn("Set-Cookie", self.response_headers)
                self.assertEqual(self.response_headers["X-Robots-Tag"], "noindex, nofollow")
            for path in (
                "/revision",
                "/comunidad",
                "/version",
                "/operaciones",
                "/api/queue",
                "/api/operations",
            ):
                self.request(path, 404, HTTP_AUTHORIZATION=credentials)
            for path in ("/api/report", "/api/decision", "/api/area", "/api/simulate"):
                self.request(path, 404, {}, HTTP_AUTHORIZATION=credentials)
        self.assertFalse(self.db.exists())
        with patch("services.review.web.Ledger") as ledger:
            ledger.return_value.latest.return_value = {"version": "simulation"}
            ledger.return_value.paused.return_value = []
            self.request("/api/coverage", 200)
            ledger.assert_called_once_with(self.db, read_only=True)
        tunnel = {"HTTP_HOST": "127.0.0.1:8787", "HTTP_ORIGIN": "http://127.0.0.1:8787"}
        self.request("/", 401, **tunnel)
        self.request("/revision", 401, **tunnel)
        self.request("/revision", 200, **tunnel, HTTP_AUTHORIZATION=auth)
        self.assertIn(b"/revision", self.request("/", 200, **tunnel, HTTP_AUTHORIZATION=auth))
        self.request("/api/calculator", 403, {}, HTTP_ORIGIN=tunnel["HTTP_ORIGIN"])
        self.request("/revision", 404)

    def test_public_staging_cannot_be_enabled_on_the_tunnel(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            Staging(self.db, "http://127.0.0.1:8787", "a" * 64, public_preview=True)

    def test_https_staging_and_tunnel_keep_separate_origins(self):
        key = b"x" * 32
        self.app = Staging(self.db, self.origin, hashlib.sha256(key).hexdigest())
        auth = "Basic " + base64.b64encode(b"parkagent:" + key).decode()
        tunnel = "http://127.0.0.1:8787"
        for origin, other in [(self.origin, tunnel), (tunnel, self.origin)]:
            host = origin.split("://")[1]
            self.request("/", 401, HTTP_HOST=host, QUERY_STRING="vista=publica")
            self.assertEqual(self.response_headers["X-Robots-Tag"], "noindex, nofollow")
            headers = {"HTTP_HOST": host, "HTTP_AUTHORIZATION": auth, "HTTP_COOKIE": ""}
            for query in ("", "vista=publica"):
                page = self.request("/", 200, QUERY_STRING=query, **headers)
                self.assertIn(b"data-staging", page)
                self.assertEqual(self.response_headers["Cache-Control"], "no-store")
                self.assertEqual(self.response_headers["X-Robots-Tag"], "noindex, nofollow")
                self.assertEqual(
                    "; Secure" in self.response_headers["Set-Cookie"], origin == self.origin
                )
            self.request("/api/calculator", 403, {}, HTTP_ORIGIN=other, **headers)
            self.request("/api/calculator", 400, {}, HTTP_ORIGIN=origin, **headers)
        self.assertFalse(self.db.exists())

    def test_public_database_cannot_be_modified(self):
        with closing(Ledger(self.db)):
            pass
        with closing(Ledger(self.db, read_only=True)) as ledger:
            self.assertEqual(ledger.holds("123", "test"), ("REVIEW_VERSION_MISMATCH",))
            with self.assertRaises(sqlite3.OperationalError):
                ledger.db.execute("DELETE FROM observations")

    def test_first_staging_start_creates_target_of_image_symlink(self):
        link = self.db.parent / "review"
        target = self.db.parent / "volume" / "review"
        link.symlink_to(target, target_is_directory=True)
        with (
            patch("services.delivery.server.DEFAULT_DB", link / "test.sqlite3"),
            patch("services.delivery.server.LOCAL_RATES", self.db.parent / "area.json"),
            patch.dict(os.environ, {"PARKAGENT_MODE": "staging"}, clear=True),
        ):
            first = application()
            self.assertTrue((target / "staging.key").is_file())
            self.assertEqual(application().checksum, first.checksum)

    def test_no_distributed_mode_accepts_a_mac_table(self):
        for mode in ("production", "staging"):
            with (
                patch("services.delivery.server.DEFAULT_DB", self.db),
                patch("services.delivery.server.LOCAL_RATES", Path(__file__)),
                patch.dict(os.environ, PARKAGENT_MODE=mode, PARKAGENT_ORIGIN=self.origin),
                self.assertRaisesRegex(ValueError, "privadas"),
            ):
                application()

    def test_production_requires_https_and_independent_volume(self):
        for origin in ("", "http://park.example.invalid", "https://example.invalid/path"):
            with self.assertRaises(ValueError):
                Production(self.db, origin)
        with (
            patch("services.delivery.server.DEFAULT_DB", self.db),
            patch("services.delivery.server.LOCAL_RATES", self.db.parent / "area.json"),
            patch.dict(os.environ, PARKAGENT_MODE="production", PARKAGENT_ORIGIN=self.origin),
        ):
            self.assertEqual(application().database.name, "production.sqlite3")
            self.assertFalse((self.db.parent / "staging.key").exists())
            (self.db.parent / "staging.sqlite3").touch()
            with self.assertRaises(ValueError):
                application()
            os.environ["PARKAGENT_MODE"] = "typo"
            with self.assertRaises(ValueError):
                application()

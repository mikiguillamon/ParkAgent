"""Private, authenticated WSGI staging. No public registration, access logs or production mode."""

import base64
import hashlib
import hmac
import os
import re
import secrets
from contextlib import closing
from email.message import Message
from http import HTTPStatus
from io import BytesIO
from threading import Lock
from urllib.parse import urlsplit

from waitress import serve

from services.delivery.seed import restore
from services.delivery.update import DERIVED, UPDATES
from services.ingestion.fetch import RAW, version
from services.ingestion.parking import catalog
from services.review.store import DEFAULT_DB, Ledger
from services.review.web import Routes, load_city

DB = DEFAULT_DB.with_name("staging.sqlite3")


class Request(Routes):
    """Adapt the existing routing and response policy to a WSGI request."""

    def __init__(self, app, env):
        self.server = app
        self.path = env["PATH_INFO"] + "?" + env.get("QUERY_STRING", "")
        self.command = env["REQUEST_METHOD"]
        self.headers = Message()
        for header in ("Host", "Origin", "Cookie", "Content-Length", "Content-Type"):
            key = header.upper().replace("-", "_")
            self.headers[header] = env.get(key if key.startswith("CONTENT_") else "HTTP_" + key, "")
        self.rfile = env["wsgi.input"]
        self.wfile = BytesIO()
        self.out = []

    def send_response(self, status):
        self.status = status

    def send_header(self, name, value):
        self.out.append((name, value))

    def end_headers(self):
        pass


class Staging:
    simulation = True
    community_only = False

    def __init__(self, database, origin, checksum):
        self.database = database
        self.origin = origin
        self.checksum = checksum
        self.city_lock = Lock()
        self.city = None
        if not re.fullmatch(r"[a-f0-9]{64}", checksum):
            raise ValueError("Falta PARKAGENT_ADMIN_SHA256. Usa una clave aleatoria de 32 bytes.")
        if (
            not re.fullmatch(
                r"http://127\.0\.0\.1:[0-9]{2,5}|https://[a-z0-9.-]+(:[0-9]+)?", origin
            )
            or not urlsplit(origin).hostname
        ):
            raise ValueError("Origen de staging inválido")

    def authenticated(self, header):
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "basic":
            return False
        try:
            user, _, key = base64.b64decode(token, validate=True).partition(b":")
        except ValueError:
            return False
        return (
            user == b"parkagent"
            and len(key) >= 32
            and hmac.compare_digest(hashlib.sha256(key).hexdigest(), self.checksum)
        )

    def __call__(self, env, start_response):
        def answer(code, body=b"", headers=()):
            start_response(
                f"{code} {HTTPStatus(code).phrase}",
                [("Cache-Control", "no-store"), ("Content-Type", "text/plain"), *headers],
            )
            return [body]

        if env["REQUEST_METHOD"] not in ("GET", "POST"):
            return answer(405)
        if env["PATH_INFO"] == "/healthz" and env["REQUEST_METHOD"] == "GET":
            if self.city is None or not self.database.is_file():
                return answer(503)
            return answer(200, b"ok")
        if env.get("HTTP_HOST") != urlsplit(self.origin).netloc:
            return answer(403)
        if not self.authenticated(env.get("HTTP_AUTHORIZATION", "")):
            return answer(401, headers=[("WWW-Authenticate", 'Basic realm="ParkAgent staging"')])
        try:
            request = Request(self, env)
            request.do_GET()
            start_response(f"{request.status} {HTTPStatus(request.status).phrase}", request.out)
            return [request.wfile.getvalue()]
        except (OSError, RuntimeError, TypeError, IndexError) as exc:
            print("Fallo de solicitud:", type(exc).__name__, flush=True)
            return answer(500)


def initialize():
    for path in (RAW, DERIVED, UPDATES, DB.parent):
        path.resolve().mkdir(parents=True, exist_ok=True)
    restore()
    with closing(Ledger(DB)) as ledger:
        if not ledger.latest():
            ledger.sync(DERIVED / version()[:12], paired_parking=catalog()[1])


def admin_digest(file):
    # Generate a separate key on the server without an exchange of secrets.
    if not file.exists():
        with open(file, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as f:
            f.write(secrets.token_urlsafe(36) + "\n")
    secret = file.read_text().strip()
    if len(secret) < 32:
        raise ValueError("Credencial local incompleta")
    return hashlib.sha256(secret.encode()).hexdigest()


def main():
    os.umask(0o077)
    initialize()
    app = Staging(
        DB,
        os.environ.get("PARKAGENT_ORIGIN", "http://127.0.0.1:8787"),
        os.environ.get("PARKAGENT_ADMIN_SHA256") or admin_digest(DB.parent / "staging.key"),
    )
    with closing(Ledger(DB)) as ledger:
        city = load_city(app, ledger)
        print(
            "Staging",
            city.version[:12],
            len(city.addresses),
            len(city.parks),
            city.map_data["parking_counts"]["prices"],
            "tarifas",
        )
    serve(
        app,
        host="0.0.0.0",
        port=8080,
        threads=4,
        channel_timeout=30,
        max_request_body_size=4096,
        max_request_header_size=16384,
        expose_tracebacks=False,
        ident="ParkAgent",
    )


if __name__ == "__main__":
    main()

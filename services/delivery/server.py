"""Isolated WSGI applications for staging and the public planner."""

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
from threading import Lock, Thread
from urllib.parse import urlsplit

from waitress import serve

from services.app.prices import LOCAL_RATES
from services.delivery.seed import restore
from services.delivery.update import DERIVED, UPDATES, refresh_while_open
from services.ingestion.fetch import RAW, version
from services.ingestion.parking import catalog
from services.review.store import DEFAULT_DB, Ledger
from services.review.web import Routes, load_city

PUBLIC_ROUTES = {
    "GET": {
        "/",
        "/app.js",
        "/choices.js",
        "/parking-labels.js",
        "/reminders.js",
        "/icon-192.png",
        "/icon-512.png",
        "/municipios",
        "/municipios.js",
        "/municipios.css",
        "/api/municipios",
        "/map.js",
        "/locations.js",
        "/calculator.js",
        "/app.css",
        "/text.js",
        "/icon.svg",
        "/manifest.webmanifest",
        "/sw.js",
        "/common.js",
        "/favicon.ico",
        "/api/city",
        "/api/coverage",
    },
    "POST": {"/api/compare", "/api/option", "/api/stay", "/api/calculator"},
}


class Request(Routes):
    """Adapt the existing routing and response policy to a WSGI request."""

    def __init__(self, app, env, origin, *, read_only):
        self.server = app
        self.request_origin = origin
        self.read_only = read_only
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


class Application:
    distributed = True
    community_only = False
    public_site = False
    preview_origin = None
    simulation = False

    def __init__(self, database, origin):
        self.database = database
        self.origin = origin
        self.origins = {urlsplit(origin).netloc: origin}
        self.city_lock = Lock()
        self.city = None

    def __call__(self, env, start_response):
        private_headers = [] if self.public_site else [("X-Robots-Tag", "noindex, nofollow")]

        def answer(code, body=b"", headers=()):
            start_response(
                f"{code} {HTTPStatus(code).phrase}",
                [
                    ("Cache-Control", "no-store"),
                    ("Content-Type", "text/plain"),
                    *private_headers,
                    *headers,
                ],
            )
            return [body]

        if env["REQUEST_METHOD"] not in ("GET", "POST"):
            return answer(405)
        if env["PATH_INFO"] == "/healthz" and env["REQUEST_METHOD"] == "GET":
            if self.city is None or not self.database.is_file():
                return answer(503)
            return answer(200, b"ok")
        origin = self.origins.get(env.get("HTTP_HOST"))
        if not origin:
            return answer(403)
        # Select the policy per request. A cached Basic header cannot open the desk on HTTPS.
        read_only = self.public_site or origin == self.preview_origin
        if read_only:
            if env["PATH_INFO"] not in PUBLIC_ROUTES[env["REQUEST_METHOD"]]:
                return answer(404)
        elif not self.authenticated(env.get("HTTP_AUTHORIZATION", "")):
            return answer(401, headers=[("WWW-Authenticate", 'Basic realm="ParkAgent staging"')])
        elif env["PATH_INFO"] == "/version" and env["REQUEST_METHOD"] == "GET":
            sha = os.environ.get("SOURCE_COMMIT", "")
            return answer(200, sha.encode() if re.fullmatch("[0-9a-f]{40}", sha) else b"local")
        try:
            request = Request(self, env, origin, read_only=read_only)
            request.do_GET()
            start_response(
                f"{request.status} {HTTPStatus(request.status).phrase}",
                [*private_headers, *request.out],
            )
            return [request.wfile.getvalue()]
        except (OSError, RuntimeError, TypeError, IndexError) as exc:
            print("Fallo de solicitud:", type(exc).__name__, flush=True)
            return answer(500)


class Production(Application):
    public_site = True

    def __init__(self, database, origin):
        if not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+", origin):
            raise ValueError("Producción necesita un origen HTTPS sin ruta ni puerto")
        super().__init__(database, origin)


class Staging(Application):
    simulation = True

    def __init__(self, database, origin, checksum, *, public_preview=False):
        super().__init__(database, origin)
        self.checksum = checksum
        if not re.fullmatch(r"[a-f0-9]{64}", checksum):
            raise ValueError("Falta PARKAGENT_ADMIN_SHA256. Usa una clave aleatoria de 32 bytes.")
        if (
            not re.fullmatch(
                r"http://127\.0\.0\.1:[0-9]{2,5}|https://[a-z0-9.-]+(:[0-9]+)?", origin
            )
            or not urlsplit(origin).hostname
        ):
            raise ValueError("Origen de staging inválido")
        # A domain does not disable the existing authenticated SSH tunnel.
        if origin.startswith("https://"):
            self.origins["127.0.0.1:8787"] = "http://127.0.0.1:8787"
            if public_preview:
                self.preview_origin = origin
        elif public_preview:
            raise ValueError("La vista abierta de staging requiere HTTPS")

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


def initialize(database):
    for path in (RAW, DERIVED, UPDATES, database.parent):
        path.resolve().mkdir(parents=True, exist_ok=True)
    restore()
    with closing(Ledger(database)) as ledger:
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


def application():
    mode = os.environ.get("PARKAGENT_MODE", "staging")
    if mode not in ("staging", "production"):
        raise ValueError("Entorno desconocido")
    database = DEFAULT_DB.with_name(mode + ".sqlite3")
    if LOCAL_RATES.exists():
        raise ValueError("El despliegue no admite tarifas privadas")
    if mode == "production":
        if (database.parent / "staging.sqlite3").exists() or (
            database.parent / "staging.key"
        ).exists():
            raise ValueError("Producción requiere una imagen y un volumen sin datos internos")
        return Production(database, os.environ.get("PARKAGENT_ORIGIN", ""))
    if (database.parent / "production.sqlite3").exists():
        raise ValueError("El volumen de producción no admite staging")
    database.parent.resolve().mkdir(parents=True, exist_ok=True)
    return Staging(
        database,
        os.environ.get("PARKAGENT_ORIGIN", "http://127.0.0.1:8787"),
        os.environ.get("PARKAGENT_ADMIN_SHA256") or admin_digest(database.parent / "staging.key"),
        public_preview=os.environ.get("PARKAGENT_PUBLIC_STAGING") == "1",
    )


def main():
    os.umask(0o077)
    app = application()
    database = app.database
    initialize(database)
    with closing(Ledger(database)) as ledger:
        city = load_city(app, ledger)
        print(
            type(app).__name__,
            city.version[:12],
            len(city.addresses),
            len(city.parks),
            city.map_data["parking_counts"]["prices"],
            "tarifas de parking",
        )
    Thread(
        target=refresh_while_open,
        args=(database, database.stem),
        name="parkagent-refresh",
        daemon=True,
    ).start()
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

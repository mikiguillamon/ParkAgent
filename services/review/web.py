"""Shared request routes and the loopback-only Mac HTTP adapter."""

import hashlib
import json
import re
import secrets
from contextlib import closing
from datetime import datetime
from enum import Enum
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit

from services.app.planner import City, period, simulate
from services.app.prices import LOCAL_RATES, manual_price
from services.delivery.update import status
from services.ingestion.fetch import ROOT
from services.ingestion.parking import active_directory

from . import policy, signs
from .community import Community
from .store import Ledger

WEB = Path(__file__).with_name("ui")
ASSETS = {
    "/comunidad": "community.html",
    "/common.js": "common.js",
    "/community.js": "community.js",
    "/style.css": "style.css",
}
INTERNAL = {"/revision": "desk.html", "/desk.js": "desk.js"}
SIGN_ASSETS = {"/senales": "sign.html", "/sign.js": "sign.js", "/sign.css": "sign.css"}
APP = ROOT / "services/app/ui"
REGIONAL = ROOT / "services/regional/ui"
REGIONAL_ASSETS = {
    "/municipios": "municipios.html",
    "/municipios.js": "municipios.js",
    "/municipios.css": "municipios.css",
}
PLANNER = {
    "/": "index.html",
    "/operaciones": "operations.html",
    **{
        "/" + name: name
        for name in (
            "app.js",
            "choices.js",
            "parking-labels.js",
            "reminders.js",
            "icon-192.png",
            "icon-512.png",
            "map.js",
            "locations.js",
            "calculator.js",
            "app.css",
            "text.js",
            "icon.svg",
            "operations.js",
            "manifest.webmanifest",
            "sw.js",
        )
    },
}
TYPES = {
    ".png": "image/png",
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".svg": "image/svg+xml",
    ".webmanifest": "application/manifest+json",
}


def json_default(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, Enum):
        return obj.value
    raise TypeError("Objeto no serializable")


def review_dir(version):
    base = ROOT / "Data/derived/BCN" / version[:12]
    for path in sorted((base / "via").glob("*/resumen.json"), reverse=True):
        if json.loads(path.read_bytes())["base"] == version:
            return path.parent
    return base


def audit_page(file: Path):
    """Render a saved audit with today's UI, leaving the original export untouched."""
    template = {"mapa.html": "map.html", "discrepancias.html": "review.html"}[file.name]
    saved = file.read_bytes()
    # audit.py embeds a single line of JSON, with '<' escaped for inline scripts.
    # Keep older standalone exports readable if they use a different format.
    _, _, tail = saved.partition(b"\nconst data=")
    data, _, _ = tail.partition(b"\n")
    if data.startswith(b"{") and data.endswith(b"};") and b"<" not in data:
        page = (ROOT / "services/ingestion" / template).read_bytes()
        return page.replace(b"/*REVIEW_SERVER*/false", b"true").replace(b"/*DATA*/", data[:-1])
    return saved.replace(b"/*REVIEW_SERVER*/false", b"true")


def load_city(server, ledger):
    with server.city_lock:
        version = ledger.latest()["version"]
        parking = ledger.latest(True)
        if (
            not server.city
            or server.city.version != version
            or (parking and server.city.parking_version != parking["version"])
        ):
            candidate = City(ROOT / "Data/derived/BCN" / version[:12], active_directory(ledger))
            if getattr(server, "distributed", False) and (
                LOCAL_RATES.exists()
                or any(p["operator"] or p["entrances"] for p in candidate.parks.values())
            ):
                raise RuntimeError("El corte público contiene observaciones privadas")
            if candidate.version != version or (
                parking and parking["version"] != candidate.parking_version
            ):
                raise ValueError("stale")
            server.city = candidate
        return server.city


def operations(ledger, server):
    return {
        **ledger.operations(),
        "parking": load_city(server, ledger).map_data["parking_counts"],
        "updates": status(server.database),
    }


class Routes:
    read_only = False

    @property
    def origin(self):
        return getattr(self, "request_origin", self.server.origin)

    def log_message(self, *args):
        pass  # Don't log street searches or cookie values.

    def reply(self, status, data, mime="application/json", cookie=None, compressed=False):
        if not compressed and mime == "application/json":
            data = json.dumps(data, ensure_ascii=False, default=json_default).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if compressed:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        csp = "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        if self.path.split("?")[0] in ("/mapa.html", "/discrepancias.html"):
            csp += "; style-src 'unsafe-inline'; script-src 'unsafe-inline'"
        self.send_header("Content-Security-Policy", csp)
        if cookie:
            self.send_header(
                "Set-Cookie",
                f"participant={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000"
                + ("; Secure" if self.origin.startswith("https://") else ""),
            )
        self.end_headers()
        self.wfile.write(data)

    def serve(self, posting):
        host = urlsplit(self.origin).netloc
        if self.headers.get("Host") != host or (
            posting and self.headers.get("Origin") != self.origin
        ):
            return self.reply(403, {"error": "Origen no autorizado"})
        url = urlsplit(self.path)
        path = url.path
        if not posting and path == "/favicon.ico":
            return self.reply(204, b"", "image/x-icon")
        public = path in ASSETS or path in (
            "/text.js",
            "/api/tasks",
            "/api/places",
            "/api/mine",
            "/api/report",
            "/api/answer",
            "/api/withdraw",
        )
        if not public and self.server.community_only:
            return self.reply(403, {"error": "Solo comunidad"})
        if not posting and path in REGIONAL_ASSETS:
            asset = REGIONAL / REGIONAL_ASSETS[path]
            return self.reply(200, asset.read_bytes(), TYPES[asset.suffix])
        if not posting and path == "/api/municipios":
            from services.regional import snapshot

            params = parse_qs(url.query, max_num_fields=40)
            if params.get("city") == ["GIR"]:
                from services.regional.girona import scenarios

                if set(params) != {"city", "start", "end"} or any(
                    len(v) != 1 for v in params.values()
                ):
                    raise ValueError("date")
                return self.reply(200, scenarios(*period({k: v[0] for k, v in params.items()})))
            return self.reply(200, snapshot(live=params.get("live") == ["vigo"]))
        local = not self.read_only and not getattr(self.server, "distributed", False)
        if not local and (path in SIGN_ASSETS or path in ("/api/sign", "/api/sign-ocr")):
            return self.reply(404, {"error": "Ruta desconocida"})
        if posting and path == "/api/sign-ocr":
            length = int(self.headers.get("Content-Length", "0"))
            if (
                not 4 < length <= signs.MAX_BYTES
                or self.headers.get_content_type() != "application/octet-stream"
            ):
                raise ValueError("raster")
            return self.reply(200, signs.scan(self.rfile.read(length)))
        cookie = (
            None
            if self.read_only
            else SimpleCookie(self.headers.get("Cookie", "")).get("participant")
        )
        identity = cookie.value if cookie and re.fullmatch("[a-f0-9]{64}", cookie.value) else None
        assets = ASSETS | INTERNAL | SIGN_ASSETS
        if not posting and (path in assets or path in PLANNER):
            asset = APP / PLANNER[path] if path in PLANNER else WEB / assets[path]
            token = (
                secrets.token_hex(32)
                if path in ("/comunidad", "/") and not identity and not self.read_only
                else None
            )
            content = asset.read_bytes()
            if self.server.community_only and path == "/comunidad":
                content = content.replace(b"<body ", b"<body data-community-only ")
            if path == "/" and (
                self.read_only or parse_qs(url.query, max_num_fields=40).get("vista") == ["publica"]
            ):
                content = re.sub(
                    rb"<!-- internal -->.*?<!-- /internal -->", b"", content, flags=re.DOTALL
                )
                content = content.replace(b"<body ", b"<body data-public ")
            else:
                if local and path in ("/", "/revision"):
                    content = content.replace(b"<body ", b"<body data-signs ")
                if self.server.simulation and asset.suffix == ".html":
                    content = content.replace(b"<body ", b"<body data-simulation ")
            if (
                path == "/"
                and self.server.simulation
                and getattr(self.server, "distributed", False)
            ):
                content = content.replace(b"<body ", b"<body data-staging ")
            return self.reply(200, content, TYPES[asset.suffix], token)
        query = parse_qs(url.query, max_num_fields=40)
        search = query.get("q", [""])[0][:100]
        if posting:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096 or self.headers.get_content_type() != "application/json":
                raise ValueError("Se requiere un formulario JSON breve")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict) or any(
                type(v)
                is not {
                    "stationary": bool,
                    "reviewed": bool,
                    "hours": list,
                    "generation": int,
                    "revision": int,
                    "enabled": bool,
                    "authorized": bool,
                    "loading": bool,
                }.get(k, str)
                for k, v in body.items()
            ):
                raise ValueError("Formulario inválido")
        if public and not identity:
            return self.reply(403, {"error": "Abre el panel de comunidad para participar"})
        actor = hashlib.sha256(identity.encode()).hexdigest() if identity else None
        if posting and path == "/api/calculator":
            return self.reply(200, manual_price(body, *period(body)))
        with closing(Ledger(self.server.database, read_only=self.read_only)) as ledger:
            if local and path in ("/api/queue", "/api/detail", "/api/decision"):
                policy.refresh(ledger)
            if path == "/api/sign":
                if posting:
                    return self.reply(
                        200, signs.record(ledger, load_city(self.server, ledger), body)
                    )
                return self.reply(200, signs.place(ledger, query["tramo"][0]))
            if (not posting and path == "/api/city") or (
                posting and path in ("/api/stay", "/api/preview", "/api/compare", "/api/option")
            ):
                city = load_city(self.server, ledger)
                if not posting:
                    return self.reply(200, city.compressed, compressed=True)
                if path in ("/api/compare", "/api/option"):
                    return self.reply(200, city.compare(ledger, body, path == "/api/option"))
                if path == "/api/preview":
                    return self.reply(200, city.preview(ledger, body))
                return self.reply(200, city.stay(ledger, body, actor or ""))
            if posting and path == "/api/simulate":
                return self.reply(200, simulate(body))
            if not posting and path == "/api/coverage":
                return self.reply(
                    200,
                    {
                        "paused": ledger.paused(),
                        "version": ledger.latest()["version"],
                        "parking_version": ledger.latest(True)["version"]
                        if ledger.latest(True)
                        else None,
                    },
                )
            if not posting and path == "/api/operations":
                return self.reply(200, operations(ledger, self.server))
            community = Community(ledger)
            if posting and path == "/api/area":
                ledger.set_area(body["area"], body["enabled"], body["reason"])
                return self.reply(200, operations(ledger, self.server))
            if not posting:
                if path in ("/mapa.html", "/discrepancias.html"):
                    file = review_dir(ledger.latest()["version"]) / path[1:]
                    if not file.exists():
                        return self.reply(404, {"error": "Regenera la auditoría de este corte"})
                    return self.reply(200, audit_page(file), "text/html")
                if path == "/api/queue":
                    return self.reply(
                        200, {"snapshot": dict(ledger.latest()), "cases": ledger.queue()}
                    )
                if path == "/api/detail":
                    return self.reply(200, ledger.detail(query["id"][0]))
                if path == "/api/tasks":
                    return self.reply(200, community.tasks(actor, search))
                if path == "/api/places":
                    return self.reply(200, community.places(search))
                if path == "/api/mine":
                    return self.reply(200, community.mine(actor))
            elif path == "/api/decision":
                ledger.moderate(
                    body["id"], body["revision"], body["action"], body.get("reason", "")
                )
                return self.reply(200, ledger.detail(body["id"]))
            elif path == "/api/answer":
                return self.reply(200, {"token": community.answer(actor, body)})
            elif path == "/api/report":
                return self.reply(200, {"token": community.report(actor, body)})
            elif path == "/api/withdraw":
                community.withdraw(actor, body["token"])
                return self.reply(200, {"withdrawn": True})
        self.reply(404, {"error": "Ruta desconocida"})

    def do_GET(self):
        try:
            self.serve(self.command == "POST")
        except (ValueError, KeyError) as exc:
            self.reply(400, {"error": str(exc) if isinstance(exc, ValueError) else "Faltan campos"})

    do_POST = do_GET


class Handler(Routes, BaseHTTPRequestHandler):
    pass


class LocalServer(ThreadingHTTPServer):
    # A cold browser can request the module graph and PWA assets concurrently.
    request_queue_size = 32


def make_server(database, port, community_only=False, simulation=False):
    server = LocalServer(("127.0.0.1", port), Handler)
    server.origin = f"http://127.0.0.1:{server.server_port}"
    server.database = database
    server.community_only = community_only
    server.simulation = simulation
    server.city = None
    server.city_lock = Lock()
    return server

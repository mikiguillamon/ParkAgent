"""Exercise either installation on loopback without changing application data."""

import base64
import gzip
import http.client
import json
import os
from collections import Counter
from functools import partial
from pathlib import Path

from services.delivery.coverage import scopes
from services.ingestion.area import SOURCES
from services.ingestion.fetch import version


def check(host, port, origin, password=None, *, public_preview=False):
    production = password is None
    anonymous = production or public_preview
    internal_origin = "http://127.0.0.1:8787" if public_preview else origin
    if not production:
        token = base64.b64encode(("parkagent:" + password).encode()).decode()

    def request(path, status=200, *, auth=False, body=None, override=None, target=origin):
        headers = {
            "Host": target.split("://")[1],
            "Origin": target,
            "Content-Type": "application/json",
        }
        if auth and not production:
            headers["Authorization"] = "Basic " + token
        if override:
            headers.update(override)
        conn = http.client.HTTPConnection(host, port, timeout=12)
        try:
            conn.request(
                "GET" if body is None else "POST",
                path,
                headers=headers,
                body=json.dumps(body) if body is not None else None,
            )
            resp = conn.getresponse()
            raw = resp.read()
            if resp.status != status:
                raise RuntimeError(f"{path} · {resp.status} en vez de {status}")
            if (
                anonymous
                and target == origin
                and (resp.getheader("Set-Cookie") or resp.getheader("WWW-Authenticate"))
            ):
                raise RuntimeError("Credenciales inesperadas en el buscador público")
            return gzip.decompress(raw) if resp.getheader("Content-Encoding") == "gzip" else raw
        finally:
            conn.close()

    planner = partial(request, auth=not anonymous)
    request("/healthz")
    planner("/", 403, override={"Host": "invalido.example"})
    planner("/api/compare", 403, body={}, override={"Origin": "https://invalido.example"})
    if anonymous:
        for path in (
            "/revision",
            "/operaciones",
            "/comunidad",
            "/senales",
            "/sign.js",
            "/api/sign",
            "/api/queue",
            "/api/operations",
            "/version",
        ):
            request(path, 404)
        request("/api/decision", 404, body={})
        request("/api/sign-ocr", 404, body={})
        for path in ("/", "/?vista=publica"):
            page = request(path)
            if b"data-public" not in page or (b"data-staging" in page) != public_preview:
                raise RuntimeError("No se encontró la interfaz pública esperada")
        for path in (
            "/app.js",
            "/text.js",
            "/common.js",
            "/api/coverage",
            "/choices.js",
            "/reminders.js",
            "/municipios",
            "/municipios.js",
            "/municipios.css",
        ):
            request(path)
        if [c["code"] for c in json.loads(request("/api/municipios"))["cities"]] != [
            "AMB",
            "GIR",
            "VGO",
        ]:
            raise RuntimeError("Catálogo regional incompleto")
        state = "production"
    if not production:
        internal = partial(request, target=internal_origin, auth=True)
        for path in (
            "/",
            "/?vista=publica",
            "/revision",
            "/api/queue",
            "/api/operations",
            "/api/city",
            "/version",
        ):
            internal(path, 401, auth=False)
        internal("/api/decision", 401, auth=False, body={})
        if b"data-staging" not in internal("/"):
            raise RuntimeError("Falta la identificación de staging")
        internal("/revision")
        preview = internal("/?vista=publica")
        if b"data-public" not in preview or b"data-staging" not in preview:
            raise RuntimeError("Falta la vista de prueba")
        state = json.loads(internal("/api/operations"))["updates"]["status"]
        if public_preview:
            print("Buscador sin credenciales y panel privado verificados")
    city = json.loads(planner("/api/city"))
    if city["parking_counts"]["prices"] or city["parking_counts"]["entries"]:
        raise RuntimeError("Observaciones locales inesperadas")
    local, all_ids, segments = scopes(city)
    pinned = city["version"] == version()
    expected = {11: {"AZL": (300, 325), "VM": (350, 375)}, 12: {"AZL": (600,), "VM": (700, 750)}}
    ids = [
        "19" if "19" in segments else next(iter(segments)),
        "P-93308083222" if "P-93308083222" in all_ids else city["parks"][0]["id"],
    ]
    params = {
        "ids": ",".join(ids),
        "version": city["version"],
        "parking_version": city["parking_version"],
        "profile": "visitor",
        "badge": "C",
        "authorized": False,
        "start": "2026-12-14T10:00",
        "end": "2026-12-14T11:00",
    }
    scenarios = [
        ("500m", local, profile, car, hour)
        for profile, car, hour in (
            ("visitor", "no", 11),
            ("visitor", "no", 12),
            ("delivery", "no", 11),
            ("delivery", "yes", 11),
        )
    ]
    if not production:
        scenarios.extend(("BCN", all_ids, "visitor", "no", h) for h in (11, 12))
    for scope, selection, profile, car, hour in scenarios:
        stay = params | {
            "profile": profile,
            "deliveryCar": car,
            "authorized": profile == "delivery",
            "end": f"2026-12-14T{hour}:00",
        }
        quotes = {}
        for i in range(0, len(selection), 180):
            batch = stay | {"ids": ",".join(selection[i : i + 180])}
            quotes.update(json.loads(planner("/api/compare", body=batch)))
        if quotes.keys() != set(selection):
            raise RuntimeError("Comparación incompleta")
        counts = {}
        budgets = Counter()
        for uid, q in quotes.items():
            zone = segments[uid]["zone"] if uid in segments else "P"
            totals = counts.setdefault(zone, [0, 0])
            totals[1] += 1
            if budget := q.get("budget"):
                kind = budget["kind"]
                if (
                    zone != "P"
                    or q["cents"] is not None
                    or q["group"] == "excluded"
                    or (profile == "delivery" and car == "no")
                    or kind not in {"city", "record", "ceiling"}
                    or (kind == "city" and not 0 < budget["low"] <= budget["high"])
                    or (kind != "city" and budget["amount"] <= 0)
                ):
                    raise RuntimeError("Referencia de parking inesperada")
                budgets[kind] += 1
            if q["cents"] is None:
                continue
            if (
                zone not in ("AZL", "VM")
                or q.get("source") != "OF312"
                or q.get("url") != SOURCES["OF312"]["url"]
                or q["cents"] not in expected[hour][zone]
                or (profile == "delivery" and car == "no")
            ):
                raise RuntimeError("Origen o total inesperado")
            totals[0] += 1
        if (
            profile == "visitor"
            and (pinned or scope == "BCN")
            and not any(n for n, _ in counts.values())
        ):
            raise RuntimeError("Sin estimaciones de referencia")
        if (
            pinned
            and city["parking_version"].startswith("P-bcbae42ea8ea")
            and profile == "visitor"
            and scope == "500m"
            and budgets != {"ceiling": 1, "record": 1, "city": 13}
        ):
            raise RuntimeError("Revisar las referencias de Ali Bei")
        print(scope, profile, car, hour, counts, "referencias", dict(budgets))
    saturday = params | {"ids": "8999", "start": "2026-12-12T10:00", "end": "2026-12-12T11:00"}
    dum = json.loads(planner("/api/compare", body=saturday)).get("8999")
    if pinned and (not dum or dum["cents"] is not None or dum["state"] != "conflict"):
        raise RuntimeError("Contraste de sábado inesperado")
    manual = {
        "start": params["start"],
        "end": params["end"],
        "amount": "1,50",
        "fraction": "15",
        "minimum": "0",
        "cap": "",
    }
    if json.loads(planner("/api/calculator", body=manual))["cents"] != 600:
        raise RuntimeError("Calculadora del cartel")
    street = json.loads(planner("/api/stay", body=params | {"segment": ids[0]}))
    garage = json.loads(planner("/api/option", body=params | {"ids": ids[1]}))[ids[1]]
    if (
        garage["park"]["operator"]
        or garage["park"]["entrances"]
        or garage["cents"] is not None
        or street["estimated_cost_cents"] is not None
        or street["status"] != "unknown"
        or (anonymous and (street["tasks"] or street["alerts"]))
    ):
        raise RuntimeError("Datos inesperados en el detalle")
    print(
        "OK",
        city["version"][:12],
        len(city["segments"]),
        len(city["parks"]),
        state,
    )


if __name__ == "__main__":
    internal = Path("Data/review/staging.key")
    if os.environ.get("PARKAGENT_MODE") == "production":
        check("127.0.0.1", 8080, os.environ["PARKAGENT_ORIGIN"])
    elif internal.is_file():
        check(
            "127.0.0.1",
            8080,
            os.environ.get("PARKAGENT_ORIGIN", "http://127.0.0.1:8787"),
            internal.read_text().strip(),
            public_preview=os.environ.get("PARKAGENT_PUBLIC_STAGING") == "1",
        )
    else:
        check(
            "127.0.0.1",
            int(os.environ.get("CHECK_PORT", "8787")),
            "http://127.0.0.1:8787",
            Path("Data/private/staging.txt").read_text().strip(),
        )

"""Exercise either installation on loopback without changing application data."""

import base64
import gzip
import http.client
import json
import os
from collections import Counter
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

from services.app.evidence import current
from services.delivery.coverage import scopes
from services.ingestion.area import SOURCES
from services.ingestion.fetch import version
from services.ingestion.street_sources import STREET_PIN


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
        for internal_path in (
            "/api/simulate",
            "/api/report",
            "/api/sign",
            "/api/area",
            "/api/answer",
        ):
            request(internal_path, 404, body={})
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
            "/parking-labels.js",
            "/reminders.js",
            "/municipios",
            "/municipios.js",
            "/municipios.css",
            "/sw.js",
            "/manifest.webmanifest",
            "/icon-192.png",
            "/icon-512.png",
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
    edition = current()
    if not edition:
        raise RuntimeError("Revisar la vigencia e integridad documental antes de publicar")
    local, all_ids, segments = scopes(city)
    if {"99999001", "99999002"} & segments.keys():
        raise RuntimeError("Aparecen los identificadores del simulador")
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
            if (
                q.get("synthetic")
                or q.get("free_verified") is not False
                or q["use"] == "compatible_known_rules"
                or q.get("alerts")
                or q.get("occupancy") != "unknown"
                or q.get("access") != "unknown"
            ):
                raise RuntimeError("Permiso, ocupación o datos internos inesperados")
            if q["cents"] is None:
                continue
            if (
                zone not in ("AZL", "VM")
                or q.get("source") != "OF312"
                or q.get("cost_state") != "ordinary"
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
    if pinned:
        # A clean install serves the dated seed until the first municipal fetch.
        original = json.loads(STREET_PIN.read_bytes())["files"]["B10"]
        age = datetime.now(UTC) - datetime.fromisoformat(original["retrieved_at"])
        fresh = timedelta(0) <= age <= timedelta(hours=36)

        def option(uid, a, b, **overrides):
            body = params | {"ids": uid, "start": "2026-12-" + a, "end": "2026-12-" + b} | overrides
            q = json.loads(planner("/api/option", body=body))[uid]
            if (
                q["free_verified"]
                or q.get("synthetic")
                or q.get("alerts")
                or q["use"] == "compatible_known_rules"
            ):
                raise RuntimeError("Falso permiso o datos internos")
            if uid in segments and q.get("edition") != edition["version"]:
                raise RuntimeError("Revisar edición documental")
            return q

        for uid, expected_price in (("19", 375), ("7", 325)):
            q = option(uid, "14T10:00", "14T11:00")
            if (
                q["cents"] != expected_price
                or q["source"] != "OF312"
                or (q.get("rate_basis") == "published") != fresh
                or not q["first_action"]["conditional"]
            ):
                raise RuntimeError("Tarifa de control sin procedencia")
        night = option("19", "14T22:00", "15T08:00")
        after = option("19", "14T22:00", "15T08:01")
        if (
            night["cents"] is not None
            or night.get("area_free_until") != ("2026-12-15T08:00:00+01:00" if fresh else None)
            or night["timing"]["free_hint"] != fresh
            or (not fresh and night.get("area_check") != "inventory")
            or night["fee_kind"] != "outside"
            or night["fee_cents"] != 0
            or after["cents"] is not None
            or after["fee_cents"] is not None
            or after.get("area_free_until")
            or after["timing"]["free_hint"]
            or after["first_action"]["kind"] != "ticket"
            or after["first_action"]["at"] != "2026-12-15T08:00:00+01:00"
        ):
            raise RuntimeError("Transición nocturna de Ali Bei incorrecta")
        blue = option("7", "14T20:00", "15T09:00")
        if (
            blue.get("area_free_until") != ("2026-12-15T09:00:00+01:00" if fresh else None)
            or blue["cents"] is not None
            or blue["fee_cents"] != 0
            or (fresh and not any(e["source"] == "SMOU-FAQ" for e in blue["evidence"]))
            or (not fresh and blue.get("area_check") != "inventory")
            or option("7", "14T20:00", "15T09:01").get("area_free_until")
            or option("4934", "13T10:00", "13T11:00").get("area_free_until")
            or option("5033", "12T10:00", "12T11:00").get("area_check")
            != ("sign" if fresh else "inventory")
        ):
            raise RuntimeError("Revisar la gratuidad por horario de las zonas azules")
        dum = option(
            "8707", "14T10:00", "14T10:30", profile="delivery", authorized=True, loading=True
        )
        if (
            dum["fee_cents"] != 0
            or dum.get("area_free_until")
            or dum["fee_kind"] != "dum"
            or dum["cents"] is not None
            or dum["first_action"]["kind"] != "validate"
            or not any(e["id"] == "dum_fee" and e["source"] == "OF312" for e in dum["evidence"])
        ):
            raise RuntimeError("Revisar el supuesto de validación DUM")
        if (
            len(city["lots"]) != 843
            or option("L-111323", "14T22:00", "15T08:00")["cents"] is not None
        ):
            raise RuntimeError("Inventario B07 incompleto o interpretado como precio")
        overlap = option("967", "14T22:00", "15T08:00")
        if (
            overlap["fee_cents"] is not None
            or overlap.get("area_free_until")
            or overlap["timing"]["free_hint"]
            or overlap["horizon"]
            or not any(e["id"] == "taxi" for e in overlap["evidence"])
        ):
            raise RuntimeError("Reserva de taxi interpretada como estacionamiento ordinario")
        girona = json.loads(
            planner("/api/municipios?city=GIR&start=2026-12-12T16:00&end=2026-12-12T17:00")
        )
        if (
            girona["regimes"]["blue"]["fee_cents"] != 120
            or girona["regimes"]["blue_narcis"]["fee_cents"] != 0
            or girona["use"] != "unknown"
            or girona["cents"] is not None
        ):
            raise RuntimeError("Revisar el sábado de Girona y el ámbito de sus horarios")
        print("OK · fuentes, tique, tasa DUM y B07", edition["version"])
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

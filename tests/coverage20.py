"""Reproducible open inventory metrics, computed only on a temporary database.

Run with python -m tests.coverage20 > output/coverage-20.json
"""

import json
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import shapely
from shapely import MultiLineString, Point

from services.app.evidence import current
from services.app.planner import City
from services.delivery.coverage import scopes
from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import catalog, operator_bytes
from services.review.store import Ledger
from tests import seed_clock

SCENARIOS = {
    "sabado": ("12T10:00", "12T11:00"),
    "domingo": ("13T10:00", "13T11:00"),
    "una_hora": ("14T10:00", "14T11:00"),
    "un_minuto_mas": ("14T10:00", "14T11:01"),
    "dos_horas": ("14T10:00", "14T12:00"),
    "sobre_limite": ("14T10:00", "14T12:01"),
    "pausa": ("14T11:00", "14T14:00"),
    "cambio": ("14T19:30", "14T20:30"),
    "piloto": ("14T20:00", "14T22:00"),
    "noche": ("14T22:00", "15T08:00"),
    "reapertura": ("14T22:00", "15T08:01"),
    "dos_cambios": ("14T19:30", "15T08:30"),
    "operacion": ("14T10:00", "14T10:30"),
    "festivo": ("25T10:00", "25T11:00"),
}
VISITOR = {"profile": "visitor", "badge": "C", "authorized": False}
DELIVERY = {"profile": "delivery", "badge": "C", "loading": True, "authorized": True}
PROFILES = {
    "visitante": (VISITOR, SCENARIOS.keys()),
    "reparto": (DELIVERY, ("operacion", "una_hora", "noche")),
    "sin_autorizacion": (DELIVERY | {"authorized": False}, ("operacion",)),
    "sin_operacion": (DELIVERY | {"loading": False}, ("operacion",)),
    "residente": (VISITOR | {"residence": "local"}, ("una_hora", "noche")),
    "fuera_zona": (VISITOR | {"residence": "other"}, ("una_hora",)),
}


def counters(q, segment, profile):
    price = q["cents"]
    if q["condition"] == "withdrawn":
        raise ValueError("Edición retirada durante la medición")
    if price is not None and (price <= 0 or q.get("source") != "OF312" or q["group"] == "excluded"):
        raise ValueError("Total de calle sin justificar")
    if q["free_verified"] or q["use"] == "compatible_known_rules":
        raise ValueError("Se requiere revisión independiente de cualquier permiso o cero nuevo")
    if q["fee_cents"] == 0 and q["fee_kind"] not in ("outside", "dum"):
        raise ValueError("Hipótesis de cuota nula sin grupo")
    if q["fee_cents"] == 0:
        common = (
            q["cents"] is None
            and q["state"] != "conflict"
            and q["group"] != "excluded"
            and not segment["conflict"]
            and not segment["work"]
        )
        outside = (
            q["fee_kind"] == "outside"
            and q["timing"]["state"] == "outside"
            and segment["zone"] in ("VM", "AZL")
            and profile["profile"] == "visitor"
        )
        dum = (
            q["fee_kind"] == "dum"
            and segment["zone"] == "DUM"
            and q["timing"]["state"] == "inside"
            and q["minutes"] <= 30
            and q["first_action"]["kind"] == "validate"
            and profile == DELIVERY
        )
        if not common or not (outside or dum):
            raise ValueError(f"Revisar el supuesto de cuota nula de {segment['id']}")
    if q.get("area_free_until") and (
        q["fee_cents"] != 0
        or q["fee_kind"] != "outside"
        or q.get("area_check")
        or q["first_action"]
        or q["state"] != "outside"
        or q["use"] != "unknown"
        or (profile.get("residence") == "local" and segment["zone"] == "VM")
        or datetime.fromisoformat(q["area_free_until"]).hour != {"VM": 8, "AZL": 9}[segment["zone"]]
    ):
        raise ValueError(f"Etiqueta de gratuidad AREA sin respaldo en {segment['id']}")
    row = Counter(
        [
            "tramos",
            "horario/" + q["timing"]["state"],
            "uso/" + q["use"],
            "coste/" + q["cost_state"],
            "condicion/" + q["condition"],
        ]
    )
    row.update(
        ceros=int(price == 0),
        gratis=int(q["free_verified"]),
        gratis_area=int(bool(q.get("area_free_until"))),
        permisos=int(q["use"] == "compatible_known_rules"),
        positivos=int(price is not None and price > 0),
        cuota_nula=int(q["fee_cents"] == 0),
    )
    if q["group"] == "excluded":
        row["descartados"] += 1
    if q["timing"]["free_hint"]:
        row["indicios"] += 1
    if q.get("state") == "conflict" or q["condition"] in ("season", "vh", "conflict"):
        row["conflictos"] += 1
    if price is None:
        row["sin_total/" + q["reason"]] += 1
    if q["fee_cents"] is not None:
        row["supuesto/" + q["fee_kind"]] += 1
    return row


def measure(city, ledger):
    edition = current(today=seed_clock().date())
    if not edition:
        raise ValueError("Edición sin revisar")
    local, _, segments = scopes(city.map_data)
    local = set(local) & segments.keys()
    ids = sorted(segments)
    shapes = [MultiLineString(segments[i]["lines"]) for i in ids]
    areas = city.map_data["areas"]
    # One representative point per municipal neighborhood, including uncovered areas.
    distances = shapely.distance([[Point(a["point"])] for a in areas], shapes)
    output = {
        "inventario": city.version,
        "parkings": city.parking_version,
        "normativa": edition["version"],
        "destinos": {a["name"]: a["point"] for a in areas},
        "muestra": "Un punto interior por barrio municipal. Distancia en metros del plano local al tramo. Frecuencias de datos, sin medir permiso, acierto ni ocupación.",
        "B07": dict(
            Counter(
                "cautela" if p["work"] or p["conflict"] else "sin_cruces"
                for p in city.map_data["lots"]
            )
        ),
        "escenarios": {},
    }
    for name, (profile, cases) in PROFILES.items():
        for key in cases:
            a, b = SCENARIOS[key]
            params = {
                "version": city.version,
                "parking_version": city.parking_version,
                "start": "2026-12-" + a,
                "end": "2026-12-" + b,
                **profile,
            }
            quotes = {}
            for i in range(0, len(ids), 180):
                quotes.update(city.compare(ledger, params | {"ids": ",".join(ids[i : i + 180])}))
            if quotes.keys() != segments.keys():
                raise ValueError("Consulta incompleta")
            family, neighborhood = defaultdict(Counter), defaultdict(Counter)
            total, near = Counter(), Counter()
            for uid in ids:
                until = quotes[uid].get("area_free_until")
                if until and until[:16] < params["end"]:
                    raise ValueError(f"Reapertura anterior a la salida en {uid}")
                values = counters(quotes[uid], segments[uid], profile)
                total.update(values)
                if uid in local:
                    near.update(values)
                family[segments[uid]["zone"]].update(values)
                neighborhood[segments[uid]["area"]].update(values)
            reach = {}
            for signal, test in {
                "total": lambda q: q["cents"] is not None,
                "indicio": lambda q: q["timing"]["free_hint"],
                "supuesto": lambda q: q["fee_cents"] is not None,
                "gratis": lambda q: q["free_verified"],
                "gratis_area": lambda q: bool(q.get("area_free_until")),
            }.items():
                mask = [test(quotes[i]) for i in ids]
                reach[signal] = {
                    r: int((distances[:, mask] <= r).any(axis=1).sum()) for r in (250, 500, 1000)
                }
            output["escenarios"][name + "/" + key] = {
                "consulta": params,
                "BCN": total,
                "500m": near,
                "familia": family,
                "barrio": neighborhood,
                "destinos": reach,
            }
    if current(today=seed_clock().date()) != edition:
        raise ValueError("La edición ha cambiado")
    return output


def run():
    base = ROOT / "Data/derived/BCN" / version()[:12]
    with (
        TemporaryDirectory() as work,
        patch("services.ingestion.parking.operator_bytes", return_value=operator_bytes(Path(work))),
        closing(Ledger(Path(work) / "simulation.sqlite3", clock=seed_clock)) as ledger,
    ):
        city = City(base)
        ledger.sync(base, paired_parking=catalog()[1])
        return measure(city, ledger)


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True, indent=2))

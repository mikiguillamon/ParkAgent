"""Trace comparisons without treating a publication date as a regulation's validity."""

import json
import re
from datetime import date

from .fetch import SERIES

LABELS = {
    "B01": "Tramos AREA",
    "B02": "Horarios AREA",
    "B03": "Tarifas AREA",
    "B04": "Señales",
    "BCN-TIP": "Tipos de señal",
    "B05": "Soportes",
    "B06": "Mobiliario",
    "B07": "Reservas",
    "B08": "Registro diario DUM",
    "B10": "Obras",
    "BCN-COL": "Colores AREA",
    "BCN-BAR": "Barrios",
}
FIELDS = {
    "dum_text": ("Horario", "B02", "horario", "horario"),
    "dum_capacity": ("Capacidad", "B01", "PLACES", "plazas"),
    "dum_hours_only": ("Solo en horario", "B02", "soloEnHorario", "soloEnHorario"),
}
ISSUES = {
    "malformed_time": ("Minutos mal formados", "B02", "horario"),
    "invalid_capacity": ("Capacidad inválida", "B01", "PLACES"),
    "check_geometry": ("Geometría por revisar", "B01", "ID_TRAM"),
    "boundary": ("Límite de barrio", "B01", "ID_TRAM"),
    "outside": ("Fuera del límite", "B01", "ID_TRAM"),
    "missing_schedule": ("Referencia de horario ausente", "B01", "ID_HORARIO"),
    "missing_tariff": ("Referencia de tarifa ausente", "B01", "ID_TARIFA"),
}
CHECKS = {
    "boundary": "BCN-BAR",
    "outside": "BCN-BAR",
    "missing_schedule": "B02",
    "missing_tariff": "B03",
}


def source(key, item, reference, kind):
    return {
        "name": LABELS[key],
        "publisher": item["publisher"],
        "url": item["source_url"],
        "distribution_url": item["url"],
        "sha256": item["sha256"],
        "reference": reference[:10] if reference else None,
        "reference_kind": kind,
        "retrieved_at": item["retrieved_at"],
        "file_created": item.get("created"),
        "last_modified": item.get("last_modified"),
        "catalog_modified": item.get("catalog_modified"),
        "effective_at": item.get("effective_at"),
    }


def sources(base, contrast, history):
    latest = history[-1]
    result = {}
    for entry in base["files"]:
        if entry["period"] not in (latest["period"], "aux"):
            continue
        key = entry["source_id"]
        obj = {**base["sources"][key], **entry}
        if key in SERIES:
            data = source(key, obj, entry["created"], "Alta del ZIP en el catálogo")
            data["period"] = entry["period"]
            data["csv_sha256"] = latest["tables"][key]["csv_sha256"]
            data["first_identical_period"] = next(
                row["period"]
                for row in history
                if row["tables"][key]["csv_sha256"] == data["csv_sha256"]
            )
        else:
            data = source(key, obj, entry.get("last_modified"), "Modificación según el catálogo")
        result[key] = data
    result["B08"] = source(
        "B08", contrast["feeds"]["B08"], contrast["comparison"]["date"], "Día observado"
    )
    return result


def newer(left, right, registry, field="reference"):
    dates = [registry[key].get(field) for key in (left, right)]
    if not all(dates):
        return None
    a, b = (date.fromisoformat(value[:10]) for value in dates)
    if a == b:
        return None
    return left if a > b else right


def record(flag, label, left, right, registry):
    # A missing row is evidence of a coverage gap, not an alternative value.
    compared = bool(right and all(side["value"] not in (None, "") for side in (left, right)))
    a, b = left["source"], right["source"] if right else None
    return {
        "issue": flag,
        "field": label,
        "left": left,
        "right": right,
        "newest_reference": newer(a, b, registry) if compared else None,
        "newest_effective": newer(a, b, registry, "effective_at") if compared else None,
        "status": "pending_review",
    }


def side(key, row_id, value):
    return {"source": key, "record_id": row_id, "value": value}


def discrepancies(features, comparison, colors, registry):
    result = {}
    for feature in features:
        p = feature["properties"]
        uid = p["ID_TRAM"]
        zone = re.match(r"^(\d+)\b", p.get("ADREÇA", "")) if p.get("TIPUS_TRAM") == "DUM" else None
        ids = {
            "B01": uid,
            "B02": p.get("ID_HORARIO"),
            "B03": p.get("ID_TARIFA"),
            "B08": str(int(zone[1])) if zone else None,
        }
        cases = []
        for flag in filter(None, p["incidencias"].split(", ")):
            right = None
            if flag == "dum_tariff":
                label = "Importe, fracción o máximo DUM"
                rates = comparison["b08_differences"][uid]["rates"]
                left, right = [
                    side(
                        k,
                        ids[k],
                        json.dumps(rates[k], ensure_ascii=False, sort_keys=True)
                        if rates[k]
                        else None,
                    )
                    for k in ("B03", "B08")
                ]
            elif flag in FIELDS:
                label, key, attr, delta = FIELDS[flag]
                left = side(key, ids[key], p[attr])
                right = side("B08", ids["B08"], comparison["b08_differences"][uid][delta])
            elif flag == "color_mismatch" and "TIPUS_TRAM" in p:
                label = "Color RGB"
                left = side("B01", uid, p["COLOR_RGB"])
                right = side("BCN-COL", p["TIPUS_TRAM"], colors[p["TIPUS_TRAM"]]["RGB"])
            elif flag == "dum_missing":
                label = "Zona ausente en B08"
                left = side("B01", uid, ids["B08"])
                right = side("B08", ids["B08"], None)
            else:
                label, key, attr = ISSUES.get(flag, (flag, "B01", "ID_TRAM"))
                if flag == "malformed_time" and not re.search(r":\d{3,}", p.get(attr) or ""):
                    left = side(key, p.get("ID_HORARIO1"), p.get("horario1"))
                elif flag in {"missing_schedule", "missing_tariff"}:
                    desc = "horario" if flag == "missing_schedule" else "tarifa"
                    if p.get(desc) is not None:
                        attr += "1"
                    left = side(key, uid, p.get(attr))
                else:
                    left = side(key, ids[key], p.get(attr))
                if flag in CHECKS:
                    other = CHECKS[flag]
                    right = side(other, left["value"] if other in {"B02", "B03"} else None, None)
            cases.append(record(flag, label, left, right, registry))
        if cases:
            result[uid] = cases
    for code in comparison["only_in_b08"]:
        result[f"DUM-{code}"] = [
            record(
                "only_in_b08",
                "Zona ausente en B01",
                side("B01", None, None),
                side("B08", str(code), str(code)),
                registry,
            )
        ]
    return result


def csv_rows(cases, registry, by_id):
    names = [
        "fuente",
        "conjunto",
        "publicador",
        "registro",
        "valor",
        "fecha_referencia",
        "tipo_fecha",
        "primer_csv_idéntico",
        "vigencia",
        "descarga_utc",
        "ficha",
        "distribución",
        "sha256",
    ]
    yield [
        "caso",
        "barrio",
        "dirección",
        "incidencia",
        "campo",
        "referencia_más_reciente",
        "vigencia_más_reciente",
        "estado",
        *[f"{name}_{suffix}" for suffix in ("A", "B") for name in names],
    ]
    for key, comparisons in cases.items():
        for case in comparisons:
            row = [
                key,
                by_id.get(key, {}).get("barrio"),
                by_id.get(key, {}).get("ADREÇA"),
                case["issue"],
                case["field"],
                case["newest_reference"] or "Sin orden demostrado",
                case["newest_effective"] or "No acreditada",
                "Pendiente de revisión",
            ]
            for item in (case["left"], case["right"]):
                if not item:
                    row.extend([None] * len(names))
                    continue
                meta = registry[item["source"]]
                row.extend(
                    [
                        item["source"],
                        meta["name"],
                        meta["publisher"],
                        item["record_id"],
                        item["value"],
                        meta["reference"],
                        meta["reference_kind"],
                        meta.get("first_identical_period"),
                        meta["effective_at"],
                        meta["retrieved_at"],
                        meta["url"],
                        meta["distribution_url"],
                        meta["sha256"],
                    ]
                )
            yield row

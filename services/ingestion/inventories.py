"""Read the public inventories, retaining only evidence needed for spatial QA."""

import csv
import io
import math
import re
from collections import Counter, defaultdict
from datetime import date

import shapely as geo

from .fetch import read_checked

REQUIRED = {
    "B04": "ID_Senyal Codi_Senyal ID_Suport X_ETRS89 Y_ETRS89 Data_Alta Data_Baixa",
    "BCN-TIP": "Codi_Senyal Descripció_Senyal",
    "B05": "ID_Suport X_ETRS89 Y_ETRS89 Data_Alta Data_Baixa",
    "B06": "gis_id descripcio data_alta data_baixa",
    "B07": "id_sit tipus_reserva horari nom_barri geometria_etrs89 data_alta data_baixa",
    "B10": "codi titol estat data_inici data_fi geometria_etrs89",
}
DUM = "Càrrega i descàrrega DUM"
FREE = "Estacionament lliure"
PARKING = re.compile(
    r"estacionam|aparcam|carga y descarga|càrrega i descàrrega|reserva |zona azul|zona blava|zona verd",
    re.IGNORECASE,
)


def day(raw: str) -> date:
    return date.fromisoformat(raw.split(" ")[0].replace("/", "-"))


def rows(files, key):
    """Some works polygons exceed Python's default 128 KiB field limit."""
    body = read_checked(files[key])
    reader = csv.DictReader(
        io.TextIOWrapper(io.BytesIO(body), encoding="utf-8-sig", newline=""), strict=True
    )
    names = reader.fieldnames or []
    if len(set(names)) != len(names) or not set(REQUIRED[key].split()) <= set(names):
        raise ValueError(f"Esquema no reconocido en {key}")
    previous = csv.field_size_limit(2 * 1024 * 1024)
    seen = set()
    count = 0
    try:
        for record in reader:
            if None in record or None in record.values():
                raise ValueError(f"Fila irregular en {key} línea {reader.line_num}")
            uid = record[REQUIRED[key].split()[0]].strip()
            if not uid or (key not in {"BCN-TIP", "B10"} and uid in seen):
                raise ValueError(
                    f"Identificador vacío o duplicado en {key} línea {reader.line_num}"
                )
            seen.add(uid)
            count += 1
            yield record
        if not count:
            raise ValueError(f"Sin filas en {key}")
    finally:
        csv.field_size_limit(previous)


def registered(r, when):
    start = r.get("Data_Alta", r.get("data_alta"))
    end = r.get("Data_Baixa", r.get("data_baixa"))
    return day(start) <= when and (not end or when < day(end))


def metro_coordinates(r):
    return float(r["X_ETRS89"]), float(r["Y_ETRS89"])


def usable(shape):
    if shape is None or shape.is_empty or not shape.is_valid:
        return False
    x0, y0, x1, y1 = shape.bounds
    return 400000 < x0 <= x1 < 460000 and 4500000 < y0 <= y1 < 4650000


def signs(files, when):
    """Keep the other codes on the same post. Do not copy free-text legends."""
    types = defaultdict(set)
    for r in rows(files, "BCN-TIP"):
        types[r["Codi_Senyal"]].add(r["Descripció_Senyal"])
    parking = {
        k for k, labels in types.items() if len(labels) == 1 and PARKING.search(next(iter(labels)))
    }
    stats = Counter()
    posts = {}
    for r in rows(files, "B05"):
        stats["support_rows"] += 1
        if registered(r, when):
            posts[r["ID_Suport"]] = metro_coordinates(r)
    stats["open_supports"] = len(posts)
    groups = defaultdict(list)
    latest = date.min
    for r in rows(files, "B04"):
        stats["rows"] += 1
        latest = max(latest, day(r["Data_Alta"]))
        if not registered(r, when):
            continue
        stats["open_rows"] += 1
        support, code = r["ID_Suport"], r["Codi_Senyal"]
        if support not in posts or not math.dist(posts[support], metro_coordinates(r)) <= 1:
            stats["unresolved_support"] += 1
            continue
        if code not in types:
            stats["unknown_code"] += 1
        elif len(types[code]) > 1:
            stats["ambiguous_code"] += 1
        groups[support].append((r["ID_Senyal"], code, day(r["Data_Alta"]).isoformat()))
    items = []
    for sid, signs_on_post in groups.items():
        if not any(code in parking for _, code, _ in signs_on_post):
            continue
        pt = geo.Point(posts[sid])
        if not usable(pt):
            stats["bad_geometry"] += 1
            continue
        items.append(
            (
                pt,
                {
                    "id": sid,
                    "signals": [
                        {
                            "id": uid,
                            "code": code,
                            "since": since,
                            "label": next(iter(types[code])) if code in parking else None,
                        }
                        for uid, code, since in signs_on_post
                    ],
                },
            )
        )
    return items, {
        **stats,
        "latest_registration": latest.isoformat(),
        "selected_supports": len(items),
    }


def furniture(files):
    counts = Counter()
    latest = date.min
    for r in rows(files, "B06"):
        counts[r["descripcio"]] += 1
        latest = max(latest, day(r["data_alta"]))
    return {
        "rows": counts.total(),
        "latest_registration": latest.isoformat(),
        "types": dict(counts),
    }


def reservations(files, when):
    items = []
    stats, counts = Counter(), Counter()
    latest = date.min
    for r in rows(files, "B07"):
        stats["rows"] += 1
        if not registered(r, when):
            continue
        line = geo.from_wkt(r["geometria_etrs89"], on_invalid="ignore")
        if not usable(line) or line.geom_type not in {"LineString", "MultiLineString"}:
            stats["bad_geometry"] += 1
            continue
        kind = r["tipus_reserva"]
        latest = max(latest, day(r["data_alta"]))
        counts[kind] += 1
        schedule = r["horari"].strip() if kind == DUM else ""
        if kind == DUM:
            stats["dum_with_schedule"] += bool(schedule)
            stats["dum_after_2025_q1"] += day(r["data_alta"]) > date(2025, 3, 31)
        items.append(
            (
                line,
                {
                    "id": r["id_sit"],
                    "category": kind,
                    "since": day(r["data_alta"]).isoformat(),
                    "schedule": schedule,
                    "neighborhood": r["nom_barri"],
                },
            )
        )
    return items, {**stats, "latest_registration": latest.isoformat(), "types": dict(counts)}


def works(files, when):
    """Screen for current public works only. End day included as a precaution."""
    items = []
    stats = Counter()
    codes, candidates = set(), set()
    for r in rows(files, "B10"):
        stats["rows"] += 1
        codes.add(r["codi"])
        if r["estat"].strip() != "En execució":
            continue
        stats["in_progress_rows"] += 1
        if not day(r["data_inici"]) <= when <= day(r["data_fi"]):
            stats["outside_period"] += 1
            continue
        candidates.add(r["codi"])
        polygon = geo.from_wkt(r["geometria_etrs89"], on_invalid="ignore")
        if not usable(polygon) or polygon.geom_type not in {"Polygon", "MultiPolygon"}:
            stats["bad_geometry"] += 1
            continue
        items.append(
            (
                polygon,
                {
                    "id": r["codi"],
                    "name": r["titol"].strip(),
                    "start": r["data_inici"][:10],
                    "end": r["data_fi"][:10],
                },
            )
        )
    return items, {
        **stats,
        "codes": len(codes),
        "candidate_codes": len(candidates),
        "mapped_codes": len({item["id"] for _, item in items}),
        "polygons": len(items),
    }

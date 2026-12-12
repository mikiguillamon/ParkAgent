"""Profile Barcelona candidates. No municipal rule is activated here."""

import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import shapely as geo
from pyproj import Transformer
from shapely.geometry import mapping

from . import provenance
from .fetch import AUX, CHECK, PIN, ROOT, digest, read_checked, version
from .tables import ATTRS, group_by_id, index_unique, load_series, parse_csv, profile

# Equal weight to both profiles. Reserve 20% within each stratum for calibration.
QUOTAS = {"AZL": 25, "VM": 25, "DUM": 50}
ATTRIBUTION = (
    "Open Data BCN · B:SM y Ajuntament de Barcelona · CC BY 4.0 · agrupación y control de ParkAgent"
)
PROJECT = Transformer.from_crs(4326, 25831, always_xy=True)


def issues_for(row: dict, schedules: dict, tariffs: dict, colors: dict) -> set[str]:
    flags = set()
    for suffix in ("", "1"):
        schedule = schedules.get(row["ID_HORARIO" + suffix])
        if not schedule:
            flags.add("missing_schedule")
        elif re.search(r":\d{3,}", schedule["DESCRIPCIO"]):
            flags.add("malformed_time")
        tariff = row["ID_TARIFA" + suffix]
        if (tariff or not suffix) and tariff not in tariffs:
            flags.add("missing_tariff")
    if row["TIPUS_TRAM"] not in colors:
        flags.add("unknown_category")
    elif colors[row["TIPUS_TRAM"]]["RGB"] != row["COLOR_RGB"]:
        flags.add("color_mismatch")
    if not row["PLACES"].isdigit() or int(row["PLACES"]) <= 0:
        flags.add("invalid_capacity")
    return flags


def geometry(parts: list[dict], errors: list[float]):
    lines = []
    for row in parts:
        points = []
        for end in "IF":
            xy = (float(row[f"LONGITUD_{end}"]), float(row[f"LATITUD_{end}"]))
            utm = (float(row[f"UTM_{end}X"]), float(row[f"UTM_{end}Y"]))
            if not (2 < xy[0] < 2.4 and 41.2 < xy[1] < 41.6 and all(map(math.isfinite, utm))):
                raise ValueError(f"Revisar ejes y coordenadas del ID {row['ID_TRAM']}")
            errors.append(math.dist(PROJECT.transform(*xy), utm))
            points.append(xy)
        lines.append(points)
    return geo.MultiLineString(lines)


def inspect(tables: dict, boundaries: list[dict], colors: dict, period: str):
    schedules = index_unique(tables["B02"], "ID_HORARI")
    tariffs = index_unique(tables["B03"], "ID_TARIFA")
    polygons = [geo.from_wkt(r["geometria_wgs84"]) for r in boundaries]
    if not polygons or any(not p.is_valid or p.is_empty for p in polygons):
        raise ValueError("Geometría de barrios inválida")
    index = geo.STRtree(polygons)
    features, errors = [], []
    for key, parts in group_by_id(tables["B01"]).items():
        row = parts[0]
        flags = set()
        for part in parts:
            flags.update(issues_for(part, schedules, tariffs, colors))
        if any(part[f] != row[f] for f in ATTRS for part in parts):
            flags.add("conflicting_attributes")
        line = geometry(parts, errors)
        if max(errors[-2 * len(parts) :]) > 1:
            flags.add("coordinate_difference")
        if not line.is_valid or not line.is_simple:
            flags.add("check_geometry")
        matches = index.query(line, predicate="within")
        barrio = None
        if len(matches) == 1:
            barrio = boundaries[matches[0]]["nom_barri"]
        else:
            flags.add("boundary" if index.query(line, predicate="intersects").size else "outside")
        props = {
            "ID_TRAM": key,
            "barrio": barrio,
            "periodo": period,
            "partes": len(parts),
            "lado": None,
            "estado": "sin verificar",
            "incidencias": ", ".join(sorted(flags)),
        }
        if "conflicting_attributes" not in flags:
            props.update({k: row[k] for k in ATTRS})
            for suffix in ("", "1"):
                rule = schedules.get(row["ID_HORARIO" + suffix], {})
                fee = tariffs.get(row["ID_TARIFA" + suffix], {})
                props["horario" + suffix] = rule.get("DESCRIPCIO")
                props["tarifa" + suffix] = fee.get("CODI_TARIFA")
                if not suffix:
                    props["soloEnHorario"] = rule.get("PARQUING_SOLS_DINS_HORARI")
        features.append({"type": "Feature", "geometry": mapping(line), "properties": props})
    return features, {"max_m": round(max(errors), 4), "median_m": round(median(errors), 4)}


def sample(features: list, barrios: list[str]):
    pools = {name: defaultdict(list) for name in barrios}
    totals = Counter()
    for feature in features:
        p = feature["properties"]
        name = p["barrio"]
        if name:
            totals[name] += 1
            if not p["incidencias"] and p["TIPUS_TRAM"] in QUOTAS:
                pools[name][p["TIPUS_TRAM"]].append(feature)
    # Maximize the weakest stratum, then total usable IDs, then alphabetical order.
    ranking = []
    for name, pool in pools.items():
        counts = {k: len(pool[k]) for k in QUOTAS}
        ranking.append(
            {
                "barrio": name,
                "ids": totals[name],
                **counts,
                "minimo": min(counts.values()),
                "candidatos": sum(counts.values()),
            }
        )
    ranking.sort(key=lambda r: (-r["minimo"], -r["candidatos"], r["barrio"]))
    chosen = [r["barrio"] for r in ranking if all(r[k] >= n for k, n in QUOTAS.items())][:2]
    visits = []
    for name in chosen:
        for kind, n in QUOTAS.items():
            candidates = sorted(pools[name][kind], key=sample_key)
            for i, f in enumerate(candidates[:n]):
                lon, lat = f["geometry"]["coordinates"][0][0]
                visits.append(
                    [
                        sample_key(f)[:12],
                        "ajuste" if i < n // 5 else "ciega",
                        name,
                        f["properties"]["ADREÇA"],
                        lat,
                        lon,
                    ]
                )
    return ranking, chosen, sorted(visits)


def sample_key(feature: dict) -> str:
    return digest(("parkagent-v1-" + feature["properties"]["ID_TRAM"]).encode())


def write_csv(path: Path, fields: list, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(fields)
        for row in rows:
            writer.writerow(
                [
                    "'" + v
                    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                    for v in row
                ]
            )


def write_map(output, features, areas, chosen, comparison, summary, *, trace, street=None):
    payload = {
        "version": summary["version"][:12],
        "period": summary["history"][-1]["period"],
        "date": comparison["date"][:10],
        "credit": ATTRIBUTION,
        "sources": trace["sources"],
        "areas": [],
    }
    if street:
        payload["street"] = {"date": street["as_of"], "version": street["source"]}
    for name in chosen:
        district = next(r for r in areas if r["nom_barri"] == name)
        shape = geo.from_wkt(district["geometria_wgs84"])
        segments = []
        for feature in features:
            p = feature["properties"]
            if p["barrio"] == name:
                segments.append(
                    {
                        **p,
                        "lines": feature["geometry"]["coordinates"],
                        "other": comparison["b08_differences"].get(p["ID_TRAM"], {}),
                        "issues": trace["cases"].get(p["ID_TRAM"], []),
                    }
                )
                if street:
                    segments[-1]["street"] = street["evidence"][p["ID_TRAM"]]
        payload["areas"].append(
            {
                "name": name,
                "bounds": shape.bounds,
                "outline": [list(r.coords) for r in geo.get_rings(geo.get_parts(shape))],
                "segments": segments,
            }
        )
    template = Path(__file__).with_name("map.html").read_text()
    data = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    (output / "mapa.html").write_text(template.replace("/*DATA*/", data))
    locations = {}
    for feature in features:
        p = feature["properties"]
        key = p["ID_TRAM"]
        if key in trace["cases"]:
            locations[key] = {"address": p.get("ADREÇA"), "area": p["barrio"]}
    review = {**trace, "locations": locations, "pilot": chosen, "credit": ATTRIBUTION}
    if street:
        review["street"] = payload["street"]
        review["reservations"] = street["reservations"]
    template = Path(__file__).with_name("review.html").read_text()
    data = json.dumps(review, ensure_ascii=False).replace("<", r"\u003c")
    (output / "discrepancias.html").write_text(template.replace("/*DATA*/", data))


def run(manifest: Path, contrast: Path, output: Path):
    body = manifest.read_bytes()
    corroboration = json.loads(contrast.read_bytes())
    if corroboration["base_sha256"] != digest(body):
        raise ValueError("El contraste DUM corresponde a otro inventario")
    source = json.loads(body)
    files = source["files"]
    tables, history = load_series(files)
    period = history[-1]["period"]
    aux = index_unique([f for f in files if f["source_id"] in AUX], "source_id")
    colors = index_unique(parse_csv(read_checked(aux["BCN-COL"]), "BCN-COL"), "COLORS")
    areas = json.loads(read_checked(aux["BCN-BAR"]))
    features, distance = inspect(tables, areas, colors, period)
    properties = [f["properties"] for f in features]
    by_id = index_unique(properties, "ID_TRAM")
    for flag, ids in corroboration["comparison"]["flags_by_id"].items():
        for key in ids:
            p = by_id[key]
            p["incidencias"] = ", ".join(filter(None, (p["incidencias"], flag)))
    ranking, chosen, visits = sample(features, [a["nom_barri"] for a in areas])
    selected = {v[0] for v in visits}
    for feature in features:
        case = sample_key(feature)[:12]
        if case in selected:
            feature["properties"]["caso"] = case
    flags = Counter(flag for p in properties for flag in p["incidencias"].split(", ") if flag)
    references = sum(
        "missing_" not in p["incidencias"] and "conflicting_attributes" not in p["incidencias"]
        for p in properties
    )
    summary = {
        "version": version(manifest, contrast),
        "manifest_sha256": digest(body),
        "contrast_sha256": digest(contrast.read_bytes()),
        "status": "quarantine",
        "history": history,
        "fields": {k: profile(v) for k, v in tables.items()},
        "multiple_parts": sum(p["partes"] > 1 for p in properties),
        "categories": Counter(p.get("TIPUS_TRAM") for p in properties),
        "issues_by_id": flags,
        "flagged_ids": sum(bool(p["incidencias"]) for p in properties),
        "references_resolved": references,
        "coordinate_difference": distance,
        "proposed_areas": chosen,
        "visits": len(visits),
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "metricas.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    write_csv(output / "barrios.csv", list(ranking[0]), (r.values() for r in ranking))
    blanks = [
        "fecha",
        "lado",
        "texto_señal",
        "restricción_temporal",
        "evaluabilidad",
        "observaciones",
    ]
    write_csv(
        output / "muestra.csv",
        ["caso", "grupo", "barrio", "dirección", "lat", "lon", *blanks],
        (v + [""] * len(blanks) for v in visits),
    )
    layer = {
        "type": "FeatureCollection",
        "attribution": ATTRIBUTION,
        "version": summary["version"],
        "features": features,
    }
    (output / "tramos.geojson").write_text(json.dumps(layer, ensure_ascii=False))
    registry = provenance.sources(source, corroboration, history)
    cases = provenance.discrepancies(features, corroboration["comparison"], colors, registry)
    trace = {
        "version": summary["version"],
        "sources": registry,
        "cases": cases,
        "only_in_b08": corroboration["comparison"]["only_in_b08"],
    }
    (output / "discrepancias.json").write_text(json.dumps(trace, ensure_ascii=False))
    records = provenance.csv_rows(cases, registry, by_id)
    write_csv(output / "discrepancias.csv", next(records), records)
    write_map(output, features, areas, chosen, corroboration["comparison"], summary, trace=trace)
    print(period, len(features), "ID ·", references, "con referencias ·", len(visits), "visitas")
    print(chosen, flags)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PIN)
    parser.add_argument("--contrast", type=Path, default=CHECK)
    parser.add_argument(
        "--reviews", action="store_true", help="Incorpora este corte a la cola local de revisión"
    )
    parser.add_argument(
        "--field", action="store_true", help="Prepara la copia de trabajo sin sobrescribir visitas"
    )
    args = parser.parse_args()
    code = version(args.manifest, args.contrast)[:12]
    directory = ROOT / "Data/derived/BCN" / code
    run(args.manifest, args.contrast, directory)
    if args.reviews:
        from contextlib import closing

        from services.review.store import Ledger

        with closing(Ledger()) as ledger:
            ledger.sync(directory)
            print(len(ledger.queue()), "expedientes locales")
    if args.field:
        target = ROOT / "Data/field" / f"visitas-{code}.csv"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as stream:
                stream.write((directory / "muestra.csv").read_bytes())
        print(target)

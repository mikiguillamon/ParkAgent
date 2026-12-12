"""Spatial QA for public Barcelona records. No output of this step is a parking rule."""

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

import shapely as geo
from pyproj import Transformer
from shapely.geometry import mapping, shape

from . import provenance
from .audit import PROJECT, write_csv, write_map
from .fetch import CHECK, PIN, ROOT, digest, read_checked, version
from .inventories import DUM, FREE, furniture, reservations, signs, usable, works
from .street_sources import STREET_PIN

TO_GEO = Transformer.from_crs(25831, 4326, always_xy=True)
RADII = {"posts": 6, "reservations": 3, "works": 30}
DEFAULT_DAY = date(2026, 12, 12)


def lonlat(geometry):
    return geo.transform(geometry, TO_GEO.transform, interleaved=False)


def overlap(a, b, radius):
    """Compare both fractions, since one short reservation may cover part of a long line."""
    fractions = []
    for line, other in ((a, b), (b, a)):
        if not line.length:
            return False
        corridor = other.buffer(radius, cap_style="flat")
        fractions.append(line.intersection(corridor).length / line.length)
    return min(fractions) >= 0.60


class Layer:
    def __init__(self, kind, items):
        self.kind = kind
        self.items = items
        self.index = geo.STRtree([g for g, _ in items])

    def near(self, line, *, preview=False):
        radius = RADII[self.kind]
        indices = self.index.query(line, predicate="dwithin", distance=radius)
        candidates = {}
        for idx in sorted(indices):
            geometry, props = self.items[idx]
            key = props["id"]
            distance = line.distance(geometry)
            # Some works have multiple published polygons with the same code.
            if key in candidates and candidates[key][0] <= distance:
                continue
            record = {**props, "distance_m": round(distance, 2)}
            if self.kind == "reservations":
                record["aligned"] = overlap(line, geometry, radius)
            if self.kind == "works":
                record["intersects"] = line.intersects(geometry)
            if preview:
                # Simplify only the illustration, after measuring on the original shape.
                record["preview"] = mapping(lonlat(geometry.simplify(0.25)))
            candidates[key] = (distance, record)
        return [
            r for _, r in sorted(candidates.values(), key=lambda pair: (pair[0], pair[1]["id"]))
        ]


def indicators(props, evidence):
    flags = []
    if evidence["posts"]:
        flags.append("sign_nearby")
    if evidence["works"]:
        flags.append("work_nearby")
        if any(e["intersects"] for e in evidence["works"]):
            flags.append("work_intersection")
    nearby = evidence["reservations"]
    if nearby:
        flags.append("reservation_nearby")
    if any(r["aligned"] for r in nearby):
        flags.append("reservation_aligned")
    if props.get("TIPUS_TRAM") == "DUM":
        dum = [r for r in nearby if r["category"] == DUM]
        aligned = [r for r in dum if r["aligned"]]
        flags.append("dum_nearby" if dum else "dum_not_found")
        if len(aligned) == 1 and len(dum) == 1:
            flags.append("dum_single_alignment")
            if aligned[0]["schedule"]:
                flags.append("dum_schedule_candidate")
                if "dum_text" in props["incidencias"]:
                    flags.append("dum_schedule_for_review")
        if len(dum) > 1:
            flags.append("dum_multiple")
    return flags


def cross(features, layers, selected):
    counts = {"Barcelona": Counter(), **{name: Counter() for name in selected}}
    results = {}
    for feature in features:
        p = feature["properties"]
        line = geo.transform(shape(feature["geometry"]), PROJECT.transform, interleaved=False)
        if not usable(line) or line.geom_type not in {"LineString", "MultiLineString"}:
            evidence = {k: [] for k in layers}
            flags = ["invalid_area_geometry"]
        else:
            evidence = {
                k: layer.near(line, preview=p["barrio"] in selected) for k, layer in layers.items()
            }
            flags = indicators(p, evidence)
        results[p["ID_TRAM"]] = {"flags": flags, **evidence}
        for name in ("Barcelona", p["barrio"]):
            if name in counts:
                counts[name]["segments"] += 1
                counts[name]["dum"] += p.get("TIPUS_TRAM") == "DUM"
                counts[name].update(flags)
    return results, counts


def export_free(items, target):
    """Keep municipal 'Estacionament lliure' observations separate from confirmed free use."""
    features = []
    for line, props in items:
        if props["category"] == FREE:
            features.append(
                {
                    "type": "Feature",
                    "geometry": mapping(lonlat(line)),
                    "properties": {
                        "source": "B07",
                        "id_sit": props["id"],
                        "category": FREE,
                        "since": props["since"],
                        "neighborhood": props["neighborhood"],
                        "status": "unknown",
                        "verified": False,
                    },
                }
            )
    layer = {
        "type": "FeatureCollection",
        "features": features,
        "attribution": "Ajuntament de Barcelona · Open Data BCN · CC BY 4.0 · selección y reproyección de ParkAgent",
    }
    (target / "libre-por-verificar.geojson").write_text(json.dumps(layer, ensure_ascii=False))


def run(manifest: Path, when: date, base: Path, output: Path, *, area_manifest=PIN, contrast=CHECK):
    body = manifest.read_bytes()
    files = json.loads(body)["files"]
    area = json.loads((base / "tramos.geojson").read_bytes())
    summary = json.loads((base / "metricas.json").read_bytes())
    trace = json.loads((base / "discrepancias.json").read_bytes())
    revision = version(area_manifest, contrast)
    if any(item["version"] != revision for item in (area, summary, trace)):
        raise ValueError("La capa AREA no corresponde al corte de referencia")
    registry = trace["sources"]
    for key, entry in files.items():
        registry[key] = provenance.source(
            key, entry, entry.get("last_modified"), "Modificación según el catálogo"
        )
    features = area["features"]
    if (
        not features
        or len(features) != summary["history"][-1]["ids"]
        or len({f["properties"]["ID_TRAM"] for f in features}) != len(features)
    ):
        raise ValueError("Inventario de tramos incompleto o repetido")
    selected = summary["proposed_areas"]
    posts, post_stats = signs(files, when)
    lines, reserve_stats = reservations(files, when)
    polygons, work_stats = works(files, when)
    layers = {
        "posts": Layer("posts", posts),
        "reservations": Layer("reservations", lines),
        "works": Layer("works", polygons),
    }
    evidence, counts = cross(features, layers, selected)
    report = {
        "as_of": when.isoformat(),
        "base": revision,
        "manifest_sha256": digest(body),
        "status": "observations_only",
        "radii_m": RADII,
        "sample": Counter(
            flag
            for f in features
            if f["properties"].get("caso")
            for flag in evidence[f["properties"]["ID_TRAM"]]["flags"]
        ),
        "inventory": {
            "signs": post_stats,
            "furniture": furniture(files),
            "reservations": reserve_stats,
            "works": work_stats,
        },
        "by_area": counts,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "resumen.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    (output / "evidencias.json").write_text(
        json.dumps(
            {"metadata": report, "sources": registry, "by_segment": evidence}, ensure_ascii=False
        )
    )
    export_free(lines, output)
    comparison = json.loads(contrast.read_bytes())["comparison"]
    queue = []
    related = {}
    sources = ("B02", "B08", "B07")
    for feature in features:
        p = feature["properties"]
        key = p["ID_TRAM"]
        e = evidence[key]
        if "dum_text" in p["incidencias"]:
            case = next(c for c in trace["cases"][key] if c["issue"] == "dum_text")
            matches = [r for r in e["reservations"] if r["category"] == DUM]
            related[key] = [{k: v for k, v in r.items() if k != "preview"} for r in matches]
            for r in matches or [{}]:
                queue.append(
                    [
                        key,
                        p["barrio"],
                        p["ADREÇA"],
                        case["left"]["record_id"],
                        case["left"]["value"],
                        registry["B02"]["reference"],
                        registry["B02"]["first_identical_period"],
                        case["right"]["record_id"],
                        case["right"]["value"],
                        registry["B08"]["reference"],
                        case["newest_reference"] or "Sin orden demostrado",
                        case["newest_effective"] or "No acreditada",
                        r.get("id"),
                        r.get("schedule"),
                        r.get("since"),
                        r.get("distance_m"),
                        r.get("aligned"),
                        len(matches),
                        *[
                            registry[source][field]
                            for source in sources
                            for field in ("publisher", "url", "sha256")
                        ],
                    ]
                )
    write_csv(
        output / "contraste-dum.csv",
        [
            "ID_TRAM",
            "barrio",
            "dirección",
            "id_horario_B02",
            "B02",
            "alta_zip_catálogo_B02",
            "primer_csv_idéntico_B02",
            "id_zona_B08",
            "B08",
            "día_observado_B08",
            "referencia_más_reciente_B02_B08",
            "vigencia_más_reciente_B02_B08",
            "id_sit",
            "B07",
            "alta_B07",
            "distancia_m",
            "solape_bilateral",
            "reservas_DUM_cercanas",
            *[
                f"{name}_{source}"
                for source in sources
                for name in ("publicador", "ficha", "sha256")
            ],
        ],
        queue,
    )
    districts = next(
        r for r in json.loads(area_manifest.read_bytes())["files"] if r["source_id"] == "BCN-BAR"
    )
    write_map(
        output,
        features,
        json.loads(read_checked(districts)),
        selected,
        comparison,
        summary,
        trace=trace,
        street={
            "as_of": when.isoformat(),
            "source": digest(body)[:12],
            "evidence": evidence,
            "reservations": related,
        },
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=DEFAULT_DAY)
    parser.add_argument("--manifest", type=Path, default=STREET_PIN)
    args = parser.parse_args()
    base = ROOT / "Data/derived/BCN" / version()[:12]
    output = base / "via" / f"{args.date}-{digest(args.manifest.read_bytes())[:12]}"
    report = run(args.manifest, args.date, base, output)
    print(json.dumps(report["by_area"], ensure_ascii=False, indent=2))
    print(output)

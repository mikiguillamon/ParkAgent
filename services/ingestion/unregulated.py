"""Reproduce the public B07 Estacionament lliure extract, without inferring parking rights."""

import json
from functools import lru_cache
from pathlib import Path

from .fetch import ROOT, digest, version
from .provenance import record, side, source
from .street_sources import STREET_PIN

EXTRACT = Path(__file__).with_name("b07.json")
CHECKSUM = "df3284567b9c24c403692a4f00814c34673d9d70bc97f4071d44b14fe127ecf5"


def build(*, base=None, manifest=STREET_PIN, when=None, revision=None):
    """Only materialise whitelisted municipal fields and IDs for spatial context."""
    import shapely as geo
    from shapely.geometry import shape

    from .audit import PROJECT
    from .inventories import FREE, day, registered, reservations, rows, works
    from .street import DEFAULT_DAY, Layer

    revision = revision or version()
    base = base or ROOT / "Data/derived/BCN" / revision[:12]
    when = when or DEFAULT_DAY
    files = json.loads(manifest.read_bytes())["files"]
    area = json.loads((base / "tramos.geojson").read_bytes())
    trace = json.loads((base / "discrepancias.json").read_bytes())
    if area["version"] != trace["version"] or trace["version"] != revision:
        raise ValueError("Revisar el cruce con B01")
    for key in ("B07", "B10"):
        if files[key]["license_expression"] != "CC-BY-4.0":
            raise ValueError("Revisar la licencia de " + key)
    b01 = geo.STRtree(
        [
            geo.transform(shape(f["geometry"]), PROJECT.transform, interleaved=False)
            for f in area["features"]
        ]
    )
    b07 = Layer(
        "reservations",
        [(g, item) for g, item in reservations(files, when)[0] if item["category"] != FREE],
    )
    b10 = Layer("works", works(files, when)[0])
    records = []
    for r in rows(files, "B07"):
        if r["tipus_reserva"] != FREE or not registered(r, when):
            continue
        line = geo.from_wkt(r["geometria_etrs89"])
        shape_geo = geo.from_wkt(r["geometria_wgs84"])
        if not (
            line.is_valid
            and shape_geo.is_valid
            and shape_geo.geom_type == "LineString"
            and geo.hausdorff_distance(
                line, geo.transform(shape_geo, PROJECT.transform, interleaved=False)
            )
            <= 1
        ):
            raise ValueError("Línea B07 no válida")
        nearby = b07.near(line)
        records.append(
            {
                "id": r["id_sit"],
                "address": ", ".join(
                    t for t in (r["nom_carrer"].strip(), r["num_carrer"].strip()) if t
                ),
                "area": r["nom_barri"].strip(),
                "lines": [list(shape_geo.coords)],
                "capacity": int(r["num_places"]) if r["num_places"] else None,
                "hours": r["horari"].strip() or None,
                "registered": day(r["data_alta"]).isoformat(),
                "near_area": len(b01.query(line, predicate="dwithin", distance=3)),
                "near_reservations": len(nearby),
                "aligned": [[x["id"], x["category"], x["since"]] for x in nearby if x["aligned"]],
                "intersections": [
                    [x["id"], x["start"], x["end"]] for x in b10.near(line) if x["intersects"]
                ],
            }
        )
    data = {
        "as_of": when.isoformat(),
        "attribution": "Ajuntament de Barcelona · Open Data BCN · B:SM · CC BY 4.0 · selección y cruces espaciales de ParkAgent",
        "category": FREE,
        "status": "observations_only",
        "B07": files["B07"],
        "B10": files["B10"]["sha256"],
        "B01": trace["sources"]["B01"]["sha256"],
        "records": records,
    }
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


@lru_cache(maxsize=1)
def _load(body):
    return json.loads(body)


def validated(sources, data=None):
    if data is None:
        try:
            raw = EXTRACT.read_bytes()
        except OSError:
            return None
        if digest(raw) != CHECKSUM:
            return None
        data = _load(raw)
    source = sources.get("B07", {})
    if (
        source.get("sha256") != data["B07"]["sha256"]
        or source.get("url") != data["B07"]["source_url"]
        or source.get("license_expression", data["B07"]["license_expression"]) != "CC-BY-4.0"
        or source.get("terms_url", data["B07"]["terms_url"]) != data["B07"]["terms_url"]
    ):
        return None
    return data


def free_records(sources, data=None):
    """Return observation counts, never occupancy. Invalid or missing sources fail closed."""
    data = validated(sources, data)
    if not data:
        return []
    area = sources.get("B01", {}).get("sha256") == data["B01"]
    works = sources.get("B10", {}).get("sha256") == data["B10"]
    results = []
    for item in data["records"]:
        public = {k: v for k, v in item.items() if k not in ("aligned", "intersections")}
        public["lines"] = [[point.copy() for point in line] for line in item["lines"]]
        public.update(
            url=data["B07"]["source_url"],
            near_area=item["near_area"] if area else None,
            aligned_reservations=len(item["aligned"]),
            works=len(item["intersections"]) if works else None,
        )
        results.append(public)
    return results


def review(trace, data=None):
    """Keep ambiguous B07-only objects separate from B01 segments and community tasks."""
    sources = trace["sources"]
    data = validated(sources, data)
    if not data:
        # An absent extract can never be silently replaced by the unregulated remainder.
        original = json.loads(STREET_PIN.read_bytes())["files"]["B07"]
        sources["B07-BASE"] = source(
            "B07", original, original["last_modified"], "Modificación según el catálogo"
        )
        observed = digest(EXTRACT.read_bytes()) if EXTRACT.is_file() else None
        trace["cases"]["L-BCN"] = [
            record(
                "free_source",
                "Extracto de estacionamiento libre pendiente de revisión",
                side("B07-BASE", original["distribution_id"], original["sha256"])
                | {"extract": CHECKSUM},
                side("B07", sources["B07"]["distribution_url"], sources["B07"]["sha256"])
                | {"extract": observed},
                sources,
            )
        ]
        return
    places = trace.setdefault("_curbs", {})
    for r in data["records"]:
        uid = r["id"]
        seg = "L-" + uid
        left = side("B07", uid, data["category"] + (" · " + r["hours"] if r["hours"] else "")) | {
            "registered": r["registered"],
            "capacity": r["capacity"],
            "verified": False,
        }
        issues = []
        if not (r["area"] and r["address"]):
            issues.append(
                record("free_unlocated", "Falta calle o barrio de la línea", left, None, sources)
            )
        if r["hours"]:
            issues.append(
                record(
                    "free_timed", "Estacionamiento libre con franja publicada", left, None, sources
                )
            )
        if r["aligned"]:
            nearby = [
                side("B07", k, kind) | {"registered": since} for k, kind, since in r["aligned"]
            ]
            issue = record(
                "free_reserved",
                "Estacionamiento libre alineado con otra reserva",
                left,
                nearby[0],
                sources,
            )
            issue["context"] = nearby[1:]
            issues.append(issue)
        if r["intersections"] and sources.get("B10", {}).get("sha256") == data["B10"]:
            works = [
                side("B10", k, f"Intersección con obra · {a} a {b}")
                for k, a, b in r["intersections"]
            ]
            issue = record(
                "free_work",
                "Posible afección por obras en estacionamiento libre",
                left,
                works[0],
                sources,
            )
            issue["context"] = works[1:]
            issues.append(issue)
        if issues:
            places[seg] = (r["address"], r["area"], digest(json.dumps(r["lines"]).encode()))
            trace["cases"][seg] = issues


if __name__ == "__main__":
    body = build()
    if digest(body) != CHECKSUM or body != EXTRACT.read_bytes():
        raise ValueError("El extracto B07 no coincide con los inventarios fijados")
    print("B07 verificado ·", digest(body))

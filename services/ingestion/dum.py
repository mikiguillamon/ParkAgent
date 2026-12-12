"""Independent corroboration only. Daily ticket counts do not measure free spaces."""

import argparse
import csv
import io
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from .fetch import (
    API,
    CHECK,
    HOST,
    MIME,
    PIN,
    RAW,
    archive,
    check_terms,
    digest,
    download,
    read_checked,
)
from .tables import group_by_id, index_unique, load_series

FEEDS = {
    "B08": ("estacionaments-dum", "Estacionaments_Area_DUM.json"),
    "B09": ("zones-carrega-descarrega", "opendatabcn_zones-carrega-i-descarrega-csv.csv"),
}


def collect(key: str) -> dict:
    slug, name = FEEDS[key]
    data = download(API + slug, "json")
    meta = json.loads(data)["result"]
    if meta["name"] != slug or meta["state"] != "active":
        raise ValueError(f"Ficha inesperada para {key}")
    check_terms(meta, key)
    [resource] = [r for r in meta["resources"] if r["name"] == name and r["state"] == "active"]
    url = f"{HOST}/dataset/{UUID(meta['id'])}/resource/{UUID(resource['id'])}/download"
    if resource["url"] != url or resource.get("token_required") == "Yes":
        raise ValueError(f"URL inesperada en {key}")
    kind = name.split(".")[-1]
    content = download(url, kind)
    return {
        "source_url": HOST + "/dataset/" + slug,
        "dataset_id": meta["id"],
        "publisher": meta["author"],
        "license_expression": meta.get("license_id"),
        "terms_url": meta.get("license_url"),
        "metadata_sha256": archive(data),
        "distribution_id": resource["id"],
        "name": name,
        "url": url,
        "mime": MIME[kind],
        "last_modified": resource.get("last_modified"),
        "catalog_bytes": int(resource["size"]),
        "size": len(content),
        "sha256": archive(content),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "effective_at": None,
    }


def compare(tables: dict, feeds: dict) -> dict:
    result = json.loads(read_checked(feeds["B08"]))["result"]
    zones = index_unique(result["ListaDUMS"]["ZonaDUM"], "idZonaDUM")
    if not zones or not all(type(k) is int for k in zones):
        raise ValueError("Identificadores DUM ausentes o inválidos")
    # CKAN B08 defines the join via the numeric prefix of ADREÇA, not ID_TRAM.
    prefixes = {}
    schedules = index_unique(tables["B02"], "ID_HORARI")
    flags = defaultdict(list)
    differences = {}
    for key, rows in group_by_id(tables["B01"]).items():
        row = rows[0]
        if row["TIPUS_TRAM"] != "DUM":
            continue
        match = re.match(r"^(\d+)\b", row["ADREÇA"])
        if not match or int(match[1]) in prefixes:
            raise ValueError(f"Prefijo DUM ambiguo o ausente: {key}")
        code = int(match[1])
        prefixes[code] = key
        if code not in zones:
            flags["dum_missing"].append(key)
            continue
        zone, rule = zones[code], schedules.get(row["ID_HORARIO"])
        change = {}
        if str(zone["plazas"]) != row["PLACES"]:
            flags["dum_capacity"].append(key)
            change["plazas"] = zone["plazas"]
        if rule is not None:
            if zone["horario"]["descripcion"].split() != rule["DESCRIPCIO"].split():
                flags["dum_text"].append(key)
                change["horario"] = zone["horario"]["descripcion"]
            if str(zone["horario"]["soloEnHorario"]) != rule["PARQUING_SOLS_DINS_HORARI"]:
                flags["dum_hours_only"].append(key)
                change["soloEnHorario"] = zone["horario"]["soloEnHorario"]
        if change:
            differences[key] = change

    points = list(
        csv.DictReader(io.StringIO(read_checked(feeds["B09"]).decode("utf-16")), strict=True)
    )
    if not points or len({p["register_id"].strip("\ufeff") for p in points}) != len(points):
        raise ValueError("B09 sin registros o con claves repetidas")
    return {
        "date": result["fecha"],
        "areas": len(zones),
        "matched": len(zones.keys() & prefixes.keys()),
        "only_in_b08": sorted(zones.keys() - prefixes.keys()),
        "tickets_reported": result["totalTiques"],
        "tickets_sum": sum(z["tickets"] for z in zones.values()),
        "b09": {
            "rows": len(points),
            "with_timetable": sum(bool(p["timetable"].strip()) for p in points),
            "last_modified_row": max(p["modified"] for p in points),
        },
        "flags_by_id": dict(flags),
        "b08_differences": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=PIN)
    parser.add_argument(
        "--verify", action="store_true", help="Verifica el contraste con los originales locales"
    )
    args = parser.parse_args()
    base = args.manifest.read_bytes()
    tables, _ = load_series(json.loads(base)["files"])
    previous = json.loads(CHECK.read_bytes()) if args.verify else None
    feeds = previous["feeds"] if previous else {k: collect(k) for k in FEEDS}
    report = {"base_sha256": digest(base), "feeds": feeds, "comparison": compare(tables, feeds)}
    if previous:
        if report != previous:
            raise ValueError("El contraste DUM no es reproducible")
        print("Contraste DUM verificado.")
        return
    body = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode()
    path = RAW / "manifests" / (digest(body) + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    print(path)


if __name__ == "__main__":
    main()

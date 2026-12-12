"""Cross-check the live AREA exports against the last complete quarterly edition."""

import json

from . import fetch
from .provenance import record, side, source
from .tables import group_by_id, index_unique, load_series, parse_csv

COLUMNS = {"B01": "ID_TRAM", "B02": "ID_HORARI", "B03": "ID_TARIFA"}
LABELS = {"B01": "Tramo", "B02": "Horario", "B03": "Tarifa"}


def _values(key, rows):
    """Preserve all pieces of a segment. CSV ordering alone is immaterial."""
    field = COLUMNS[key]
    if any(not r[field].isascii() or not r[field].isdecimal() for r in rows):
        raise ValueError(f"Identificador inesperado en {key}")
    if key == "B01":
        return {
            k: sorted(v, key=lambda row: tuple(row.values())) for k, v in group_by_id(rows).items()
        }
    return index_unique(rows, field)


def compare(key, quarterly, current):
    before, after = _values(key, quarterly), _values(key, current)
    if not 0.9 * len(before) <= len(after) <= 1.25 * len(before):
        raise ValueError(f"Cambio de cobertura en el CSV de {key}")
    return {
        uid: [before.get(uid), after.get(uid)]
        for uid in sorted(before.keys() | after.keys())
        if before.get(uid) != after.get(uid)
    }


def collect(tables):
    pinned = json.loads(fetch.PIN.read_bytes())["sources"]
    result = {}
    for key, name in fetch.SERIES.items():
        slug = pinned[key]["source_url"].split("/")[-1]
        entry = fetch.collect_file(key, slug, name + ".csv")
        if entry["dataset_id"] != pinned[key]["dataset_id"]:
            raise ValueError(f"Cambio de identidad del conjunto {key}")
        rows = parse_csv(fetch.read_checked(entry), key)
        meta = source(
            key, entry, entry["last_modified"], "Modificación de la ficha CSV en el catálogo"
        )
        meta.update(
            name=meta["name"] + " · CSV actual",
            **{
                k: entry[k]
                for k in ("distribution_id", "metadata_sha256", "license_expression", "terms_url")
            },
        )
        result[key] = {
            "source": meta,
            "rows": len(rows),
            "differences": compare(key, tables[key], rows),
        }
    return result


def quarterly(manifest, pinned):
    """Keep the last reviewed trio in service while examining a replacement."""
    latest, history = load_series(manifest["files"])
    approved = [
        row
        for row in history
        if all(
            row["tables"][key]["csv_sha256"] == pinned["tables"][key]["csv_sha256"]
            for key in fetch.SERIES
        )
    ]
    if not approved:
        raise ValueError("No hay una edición AREA revisada en el histórico")
    if approved[-1] == history[-1]:
        return manifest, latest, history[-1]
    # The newer ZIP is evidence only. Keep the original file identities and
    # compare by record, before letting it change any interpretation of a stay.
    period = approved[-1]["period"]
    files = [
        r for r in manifest["files"] if r["source_id"] not in fetch.SERIES or r["period"] <= period
    ]
    tables, selected = load_series(files)
    pending = {}
    for entry in manifest["files"]:
        if entry["period"] != history[-1]["period"]:
            continue
        key = entry["source_id"]
        item = manifest["sources"][key] | entry
        meta = source(key, item, entry["created"], "Alta del ZIP pendiente en el catálogo")
        meta.update(
            period=entry["period"],
            distribution_id=entry["distribution_id"],
            license_expression=item["license_expression"],
            terms_url=item["terms_url"],
        )
        pending[key] = {"source": meta, "differences": compare(key, tables[key], latest[key])}
    return manifest | {"files": files, "pending": pending}, tables, selected[-1]


def target(key, uid):
    return uid if key == "B01" else f"AREA-{key}-{uid}"


def informational(key, pair):
    """Keep colour and capacity changes on file without suppressing a tariff."""
    if key != "B01" or not pair or not all(pair):
        return False

    def relevant(rows):
        return sorted(
            sorted((k, v) for k, v in row.items() if k not in ("COLOR_RGB", "PLACES"))
            for row in rows
        )

    return relevant(pair[0]) == relevant(pair[1])


def references(props):
    keys = (("B01", "ID_TRAM"), ("B02", "ID_HORARIO"), ("B03", "ID_TARIFA"))
    for key, field in keys:
        for suffix in ("", "1"):
            if uid := props.get(field + suffix):
                yield key, uid


def holds(props, checks):
    """Link a change in a shared code to all its primary and secondary uses."""
    return tuple(
        sorted(
            {
                f"BCN:{target(key, uid)}:{category}"
                for name, category in (("current", "area_csv"), ("pending", "area_zip"))
                if checks.get(name)
                for key, uid in references(props)
                if uid in checks[name][key]["differences"]
                and not informational(key, checks[name][key]["differences"][uid])
            }
        )
    )


def review(trace, data, *, pending=False):
    """One stable case per source record, even when many segments use a tariff."""
    for key, group in data.items():
        label = key + ("-ZIP" if pending else "-CSV")
        trace["sources"][label] = group["source"]
        for uid, pair in group["differences"].items():
            values = [
                side(
                    origin,
                    uid,
                    json.dumps(value, ensure_ascii=False, sort_keys=True)
                    if value is not None
                    else None,
                )
                for origin, value in zip((key, label), pair, strict=True)
            ]
            issue = record(
                "area_zip" if pending else "area_csv",
                LABELS[key]
                + (
                    " · nuevo trimestre pendiente"
                    if pending
                    else " · contraste trimestral y CSV actual"
                ),
                *values,
                trace["sources"],
            )
            if informational(key, pair):
                issue["informational"] = True
            trace["cases"].setdefault(target(key, uid), []).append(issue)

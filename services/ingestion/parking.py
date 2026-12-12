"""Reproducible, minimized B11 extract plus separately recorded operator observations."""

import argparse
import html
import json
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .fetch import PIN, digest, read_checked
from .parking_refs import OWNER_TAGS, ceiling_group

CUT = PIN.parent / "parkings/2026-12-12"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def position(lon, lat):
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("Coordenadas B11 fuera de Barcelona")
    return [round(lon, 7), round(lat, 7)]


def in_city(coords):
    lon, lat = coords
    return 2.04 < lon < 2.267 and 41.3 < lat < 41.48


def normalize(row, *, ownership_tags=False):
    uid = str(row["register_id"])
    if not uid.isdecimal() or row["status"] != "published":
        raise ValueError("Registro B11 no publicado")
    addresses = []
    for a in row["addresses"]:
        if a["hide_address"] or a["town"].upper() != "BARCELONA":
            raise ValueError("Dirección no publicable")
        point = a["location_4326_latlon"]["geometries"][0]
        if point["type"] != "Point":
            raise ValueError("Geometría inesperada")
        addresses.append(
            {
                "text": f"{a['address_name']} {a['street_number_1'] or ''}".strip(),
                "coords": position(*point["coordinates"]),
                "area": a["neighborhood_name"],
            }
        )
    coords = position(**row["geo_epgs_4326_latlon"])
    if not in_city(coords):
        raise ValueError("Centro fuera de Barcelona")
    address = next(a for a in addresses if a["coords"] == coords)
    tags = {t["id"]: t["name"] for t in row["classifications_data"]}
    selected = [56798720, 56798721, 36800726, 70309080, 70309107]
    if ownership_tags:
        selected.extend(OWNER_TAGS)
    attrs = {v["attribute"]: v for v in row["values"]}
    table = row["timetable"] or {}
    text = "" if table.get("hide") else table.get("html") or ""
    hours = " ".join(html.unescape(re.sub("<[^>]+>", " ", text)).split())
    return {
        "id": "P-" + uid,
        "name": " ".join(row["name"].split()).removeprefix("Aparcament "),
        "created": row["created"],
        "modified": row["modified"],
        "addresses": addresses,
        "area": address["area"],
        "address": address["text"],
        "coords": coords,
        "owner": (row["ownership"] or {}).get("id"),
        "tags": [i for i in selected if i in tags],
        "hours": hours,
        "hours_id": table.get("id"),
        "alert": bool(table.get("alert") or row["warnings"]),
        "rates": {str(k): v for k, v in tags.items() if "euros" in v},
        "attributes": {
            name: [attrs[k]["id"], int(attrs[k]["value"])]
            for k, name in [(16, "capacity"), (28, "height_cm")]
            if k in attrs
        },
    }


def extract(directory):
    meta = json.loads((directory / "b11.json").read_bytes())
    if meta["license"] != "CC-BY-4.0":
        raise ValueError("Revisar la licencia")
    raw = read_checked(next(f for f in meta["files"] if f["name"].endswith(".json")))
    rows = [normalize(row, ownership_tags=meta.get("schema") == 2) for row in json.loads(raw)]
    if not rows or len({p["id"] for p in rows}) != len(rows):
        raise ValueError("Inventario vacío o duplicado")
    return ("[\n" + ",\n".join(map(canonical, rows)) + "\n]\n").encode()


def street_key(raw):
    words = re.findall(
        "[a-z0-9]+", unicodedata.normalize("NFD", raw.lower()).encode("ascii", "ignore").decode()
    )
    return [
        w
        for w in words
        if w
        not in [
            "c",
            "carrer",
            "pg",
            "passeig",
            "rbla",
            "rambla",
            "av",
            "avinguda",
            "pl",
            "placa",
            "de",
            "del",
            "d",
            "l",
            "les",
            "la",
            "el",
            "dels",
        ]
    ]


def entrance(text, addresses):
    # Only use a municipal point for a vehicle entrance explicitly named by the operator.
    exact = [
        a
        for a in addresses
        if in_city(a["coords"]) and street_key(a["text"]) == street_key(text.split(" (")[0])
    ]
    return {"text": text, "coords": exact[0]["coords"] if len(exact) == 1 else None}


def source(name, publisher, url, reference, kind, retrieved, sha):
    return {
        "name": name,
        "publisher": publisher,
        "url": url,
        "reference": reference,
        "reference_kind": kind,
        "retrieved_at": retrieved,
        "effective_at": None,
        "sha256": sha,
    }


def operator_bytes(directory):
    path = directory / "operadores.json"
    if path.exists():
        return path.read_bytes()
    return b'{"vehicle":"car","product":"rotation","entries":{}}'


def catalog(directory=CUT):
    inputs = [(directory / name).read_bytes() for name in ("b11.json", "inventario.json")]
    inputs.append(operator_bytes(directory))
    meta, records, observations = map(json.loads, inputs)
    file = next(f for f in meta["files"] if f["name"].endswith(".json"))
    if (meta["license"], observations["vehicle"], observations["product"]) != (
        "CC-BY-4.0",
        "car",
        "rotation",
    ):
        raise ValueError("Revisar licencia o producto")
    trace = {
        "sources": {},
        "cases": {},
        "locations": {},
        "observed": directory.name,
        "retrieved": file["retrieved_at"],
        "version": "P-" + digest(b"\0".join(inputs)),
    }
    parks = {}
    for rec in records:
        key = rec["id"]
        uid = key.removeprefix("P-")
        if not uid.isdecimal() or key in trace["locations"]:
            raise ValueError("ID de aparcamiento inválido")
        loc = (
            rec["name"] + " · " + rec["address"],
            rec["area"],
            digest(canonical(rec["coords"]).encode()),
        )
        trace["locations"][key] = loc
        tags = rec["tags"]
        op = observations["entries"].get(uid)
        entries = [entrance(a, rec["addresses"]) for a in op["entrances"]] if op else []
        conflicts = []
        for i, addr in enumerate(rec["addresses"]):
            if not in_city(addr["coords"]):
                conflicts.append(
                    (
                        "location",
                        "Dirección fuera de Barcelona",
                        "geo_epgs_4326_latlon",
                        str(rec["coords"]),
                        f"addresses/{i}",
                        addr["text"] + " " + str(addr["coords"]),
                    )
                )
        public = 56798720 in tags
        restricted = 56798721 in tags
        if public and restricted:
            conflicts.append(
                (
                    "access",
                    "Acceso al público",
                    "56798720",
                    "Accés al públic en general",
                    "56798721",
                    "Accés restringit",
                )
            )
        # New cuts preserve the uncertainty even if a reference can be shown.
        if (
            meta.get("schema") == 2
            and public
            and not restricted
            and 70309080 in tags
            and 36800726 in tags
            and rec["rates"]
        ):
            conflicts.append(
                (
                    "profile",
                    "Comprobar a qué vehículo y producto corresponde el precio",
                    "70309080+36800726",
                    "Turismos y rotación en la ficha, sin enlace directo al precio",
                    ",".join(rec["rates"]),
                    " / ".join(rec["rates"].values()),
                )
            )
        if op:
            for field, (identifier, value) in rec["attributes"].items():
                if field in op and value != op[field]:
                    label = "Plazas" if field == "capacity" else "Altura (cm)"
                    conflicts.append((field, label, identifier, value, field, op[field]))
            if op["minute_eur"]:
                if rec["rates"]:
                    conflicts.append(
                        (
                            "rate",
                            "Precio sin perfil frente a turismo",
                            ",".join(rec["rates"]),
                            " / ".join(rec["rates"].values()),
                            "minute_eur",
                            op["minute_eur"] + " €/min · turismo",
                        )
                    )
                calculated = int(
                    (Decimal(op["minute_eur"]) * 6000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
                )
                if calculated != op["hour_cents"]:
                    conflicts.append(
                        (
                            "rounding",
                            "Una hora (céntimos)",
                            "minute_eur",
                            f"{op['minute_eur']} €/min × 60 ≈ {calculated} ct",
                            "hour_cents",
                            str(op["hour_cents"]) + " ct",
                        )
                    )
        for code, label, lid, left, rid, right in conflicts:
            a = "B11-" + uid
            b = a if code in ("access", "location", "profile") else op["publisher"] + "-" + uid
            trace["sources"][a] = source(
                "Aparcaments",
                meta["publisher"],
                meta["url"],
                rec["modified"],
                "Modificación del registro",
                file["retrieved_at"],
                file["sha256"],
            )
            if b != a:
                trace["sources"][b] = source(
                    rec["name"],
                    op["publisher"],
                    op["url"],
                    op["observed"],
                    "Consulta de la ficha",
                    op["observed"] if op.get("sha256") else None,
                    op.get("sha256") or digest(inputs[2]),
                )
            if code == "rounding":
                a = b
            later = None
            if a != b:
                da, db = rec["modified"][:10], op["observed"][:10]
                later = b if db > da else a if da > db else None
            trace["cases"].setdefault(key, []).append(
                {
                    "issue": "parking_" + code,
                    "field": label,
                    "newest_reference": later,
                    "left": {"source": a, "record_id": uid + "/" + str(lid), "value": left},
                    "right": {"source": b, "record_id": uid + "/" + str(rid), "value": right},
                }
            )
        if (
            not public
            or restricted
            or 70309080 not in tags
            or re.search(r"\bBus\b", rec["name"], re.IGNORECASE)
        ):
            continue
        heights = [
            n
            for n in (
                rec["attributes"].get("height_cm", [None, None])[1],
                (op or {}).get("height_cm"),
            )
            if n
        ]
        parks[key] = {
            **rec,
            "zone": "P",
            "rotation": 36800726 in tags or bool(op and op["minute_eur"]),
            "van": 70309107 in tags,
            "operator": op,
            "ceiling_group": ceiling_group(rec, file["sha256"]),
            "entrances": entries,
            "pedestrian": None,
            "height": min(heights, default=None),
            "conflicts": [c[0] for c in conflicts if c[0] != "profile"],
        }
    if not observations["entries"].keys() <= {key[2:] for key in parks}:
        raise ValueError("Revisar la correspondencia con los operadores")
    trace["metrics"] = {
        "inventory": len(records),
        "public": len(parks),
        "rotation": sum(p["rotation"] for p in parks.values()),
        "entries": sum(len(p["entrances"]) for p in parks.values()),
        "located": sum(bool(e["coords"]) for p in parks.values() for e in p["entrances"]),
        "prices": sum(bool(p["operator"] and p["operator"]["minute_eur"]) for p in parks.values()),
        "issues": sum(map(len, trace["cases"].values())),
    }
    return parks, trace, meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=CUT)
    parser.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    target = args.directory / "inventario.json"
    if args.extract:
        raw = extract(args.directory)
        if target.exists() and target.read_bytes() != raw:
            raise ValueError("Guardar en otro corte")
        if not target.exists():
            target.write_bytes(raw)
    print(catalog(args.directory)[1]["metrics"])


def active_directory(ledger):
    """Resolve the exact published snapshot without falling back from a lost active one."""
    row = ledger.latest(True)
    if row is None:
        return CUT
    from .fetch import ROOT

    key = row["version"]
    if not re.fullmatch("P-[0-9a-f]{64}", key):
        raise ValueError("Versión de aparcamientos inválida")
    cached = ROOT / "Data/updates/parkings" / key / row["observed"]
    if cached.is_dir():
        return cached
    if key != catalog()[1]["version"]:
        raise ValueError("Falta el corte de aparcamientos activo")
    return CUT

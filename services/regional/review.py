"""Quarantine new inventories in independent, local review ledgers, never the active map."""

import argparse
import json
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from services.ingestion.fetch import ROOT, digest
from services.review.store import Ledger, encode

from .catalog import GIRONA, VIGO, extract, fetch, read_catalog
from .girona import warnings
from .interchange import AMB, CAPABILITIES, interchange

REVIEW = ROOT / "Data/review"
CITIES = {city["code"]: city for city in (GIRONA, VIGO, AMB)}


def source(city):
    return {
        "publisher": city["source"],
        "url": city["url"],
        "resource": city["download"],
        "sha256": city["sha256"],
        "retrieved_at": city["retrieved_at"],
        "reference": None,
        "reference_kind": "Sin fecha de referencia del inventario",
        "effective_at": None,
        "date_kind": "retrieved_at",
        "license": city["license"],
        "license_url": city["license_url"],
        **({"terms_url": CAPABILITIES} if city["code"] == "AMB" else {}),
    }


def quarantine(ledger, base, candidate):
    code = base["code"]
    if candidate["code"] != code or code not in CITIES:
        raise ValueError("Ámbitos incompatibles")
    date = datetime.fromisoformat(candidate["retrieved_at"])
    if date.utcoffset() is None:
        raise ValueError("Descarga sin zona horaria")
    date = date.astimezone(UTC)
    uid = code + "-" + digest(encode([base, candidate]).encode())
    sources = {"base": source(base), "candidate": source(candidate)}
    trace = {"version": uid, "sources": sources}
    old, new = ({p["id"]: p for p in city["places"]} for city in (base, candidate))
    changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    with ledger.db:
        ledger.db.execute("BEGIN IMMEDIATE")
        previous = ledger.latest()
        if previous and not previous["version"].startswith(code + "-"):
            raise ValueError("Usa una base regional independiente")
        if ledger.db.execute("SELECT 1 FROM snapshots WHERE version=?", (uid,)).fetchone():
            return len(changed)
        if date <= datetime.fromisoformat(base["retrieved_at"]) or (
            previous and date <= datetime.fromisoformat(previous["retrieved"])
        ):
            raise ValueError("El corte es anterior")
        # No observation date exists for the inventory. The download is a separate field.
        ledger.db.execute(
            "INSERT INTO snapshots VALUES (?,?,?,?,?,?)",
            (uid, "", date.isoformat(), ledger.now(), encode(sources), uid.split("-", 1)[1]),
        )
        seen = set()
        for key in changed:
            place = new.get(key) or old[key]
            segment = f"{code}-{key}"
            case = f"{code}:{key}:regional_record"
            seen.add(case)
            issue = {
                "field": "Cambio de inventario regional",
                "issue": "regional_record",
                "left": {"source": "base", "record_id": key, "value": old.get(key)},
                "right": {"source": "candidate", "record_id": key, "value": new.get(key)},
                "newest_reference": None,
                "newest_effective": None,
                "newest_download": "candidate",
            }
            loc = (
                place["address"] or place["name"],
                base["name"],
                digest(encode(place["coords"]).encode()),
            )
            ledger._observe(case, segment, issue, loc, trace)
        if code == "GIR":
            for place in warnings(candidate["places"]):
                key = place["id"]
                case = f"GIR:{key}:lot_scope"
                seen.add(case)
                issue = {
                    "field": "Uso general frente a cesión de aparcamiento",
                    "issue": "lot_scope",
                    "left": {
                        "source": "candidate",
                        "record_id": key,
                        "value": "prioritat=General · cost=Gratuït · regulat=no",
                    },
                    "right": {"source": "candidate", "record_id": key, "value": place["address"]},
                    "newest_reference": None,
                    "newest_effective": None,
                }
                loc = (place["address"], base["name"], digest(encode(place["coords"]).encode()))
                ledger._observe(case, f"GIR-{key}", issue, loc, trace)
        for row in ledger.db.execute("SELECT id FROM cases WHERE present=1").fetchall():
            if row["id"] not in seen:
                ledger.db.execute("UPDATE cases SET present=0 WHERE id=?", (row["id"],))
                ledger._transition(row["id"], "checking", "import", "absent", version=uid)
    return len(changed)


def refresh(city, directory):
    """Keep the original and the review in this installation, separate from the public seed."""
    code = city["code"]
    retrieved = None
    stage = "No se pudo validar el catálogo de referencia."
    try:
        base = (
            interchange() if city == AMB else next(c for c in read_catalog() if c["code"] == code)
        )
        if any(city[k] != base[k] for k in ("download", "license", "license_url")):
            raise ValueError("Revisar el origen regional")
        stage = "No se pudo descargar el inventario o comprobar sus condiciones de uso."
        raw = fetch(city)
        retrieved = datetime.now(UTC)
        stage = "Formato del inventario inesperado."
        candidate = extract(city, raw, retrieved)
        stage = "Cobertura del inventario fuera de los límites previstos."
        for old, new in (
            (base["features"], candidate["features"]),
            (len(base["places"]), len(candidate["places"])),
        ):
            if not 0.90 * old <= new <= 1.25 * old:
                raise ValueError("Cambio de cobertura")
        stage = "No se pudo conservar o verificar el original."
        volume = directory.parent if directory.name == "review" else directory
        path = volume / "raw" / code / candidate["sha256"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as file:
                file.write(raw)
        if digest(path.read_bytes()) != candidate["sha256"]:
            raise ValueError("Original dañado")
        stage = "No se pudo incorporar el inventario a la revisión local."
        with closing(Ledger(directory / f"regional-{code}.sqlite3")) as ledger:
            changes = quarantine(ledger, base, candidate)
        return {
            "status": "checked",
            "retrieved_at": candidate["retrieved_at"],
            "changes": changes,
            "records": len(candidate["places"]),
        }
    except Exception:  # noqa: BLE001
        # A failed regional feed cannot interrupt another city or disclose response bodies.
        return {
            "status": "failed",
            "retrieved_at": retrieved.isoformat() if retrieved else None,
            "error": stage,
        }


def refresh_all(directory: Path):
    """Run weekly checks independently. Pass the review directory of the current volume."""
    return {code: refresh(city, directory) for code, city in CITIES.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("code", choices=CITIES)
    parser.add_argument("--inspect", metavar="ID")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--action", choices=["take", "archive", "reopen"])
    parser.add_argument("--revision", type=int)
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    if args.action and (not args.inspect or not args.revision or args.refresh):
        parser.error("Indica expediente y revisión sin descargar otro corte")
    if args.refresh:
        result = refresh(CITIES[args.code], REVIEW)
        if result["status"] == "failed":
            raise SystemExit(f"{args.code} · {result['error']}")
    with closing(Ledger(REVIEW / f"regional-{args.code}.sqlite3")) as ledger:
        if args.action:
            ledger.moderate(args.inspect, args.revision, args.action, args.reason)
        print(
            json.dumps(
                ledger.detail(args.inspect) if args.inspect else ledger.queue(),
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()

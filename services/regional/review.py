"""Quarantine new inventories in independent, local review ledgers, never the active map."""

import argparse
import json
from contextlib import closing
from datetime import UTC, datetime

from services.ingestion.fetch import ROOT, digest
from services.review.store import Ledger, encode

from .catalog import GIRONA, VIGO, extract, fetch, read_catalog
from .girona import warnings

REVIEW = ROOT / "Data/review"


def source(city):
    return {
        "publisher": city["source"],
        "url": city["url"],
        "resource": city["download"],
        "sha256": city["sha256"],
        "retrieved_at": city["retrieved_at"],
        "reference": None,
        "effective_at": None,
        "date_kind": "retrieved_at",
        "license_url": city["license_url"],
    }


def quarantine(ledger, base, candidate):
    code = base["code"]
    if candidate["code"] != code or code not in {"GIR", "VGO"}:
        raise ValueError("Ámbitos incompatibles")
    date = datetime.fromisoformat(candidate["retrieved_at"]).astimezone(UTC)
    uid = code + "-" + digest(encode([base, candidate]).encode())
    sources = {"base": source(base), "candidate": source(candidate)}
    trace = {"version": uid, "sources": sources}
    old, new = ({p["id"]: p for p in city["places"]} for city in (base, candidate))
    with ledger.db:
        ledger.db.execute("BEGIN IMMEDIATE")
        previous = ledger.latest()
        if previous and not previous["version"].startswith(code + "-"):
            raise ValueError("Usa una base regional independiente")
        if ledger.db.execute("SELECT 1 FROM snapshots WHERE version=?", (uid,)).fetchone():
            return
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
        for key in sorted(old.keys() | new.keys()):
            if old.get(key) == new.get(key):
                continue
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("code", choices=["GIR", "VGO"])
    parser.add_argument("--inspect", metavar="ID")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--action", choices=["take", "archive", "reopen"])
    parser.add_argument("--revision", type=int)
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    if args.action and (not args.inspect or not args.revision or args.refresh):
        parser.error("Indica expediente y revisión sin descargar otro corte")
    with closing(Ledger(REVIEW / f"regional-{args.code}.sqlite3")) as ledger:
        if args.refresh:
            city = GIRONA if args.code == "GIR" else VIGO
            base = next(c for c in read_catalog() if c["code"] == args.code)
            raw = fetch(city)
            candidate = extract(city, raw, datetime.now(UTC))
            path = ROOT / "Data/raw" / args.code / candidate["sha256"]
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                with path.open("xb") as file:
                    file.write(raw)
            if digest(path.read_bytes()) != candidate["sha256"]:
                raise ValueError("Original dañado")
            quarantine(ledger, base, candidate)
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

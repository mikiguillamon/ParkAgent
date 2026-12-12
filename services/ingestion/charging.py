"""Cross-check Endolla coverage locally. A connector status never measures car spaces."""

import json
from datetime import datetime
from pathlib import Path

from .fetch import digest
from .provenance import record, side

EXTRACT = Path(__file__).with_name("ev-coverage.json")
CHECKSUM = "f735d70977592b42046ca3f557f58c4cbaa30e8d2f994c7c5d79ec7fe138b0c4"


def index(body):
    data = json.loads(body)
    if data["gelfs_version"] != "0.96":
        raise ValueError("Revisar el formato de Endolla")
    ports = {}
    for location in data["locations"]:
        for station in location["stations"]:
            for port in station["ports"]:
                ids = (location["id"], station["id"], port["id"])
                if not all(v.isascii() and v.isdecimal() for v in ids):
                    raise ValueError("Identificador de recarga inesperado")
                uid = "-".join(ids)
                if uid in ports or datetime.fromisoformat(port["last_updated"]).utcoffset() is None:
                    raise ValueError("Identificación o fecha de puerto ambigua")
                ports[uid] = {
                    "updated": port["last_updated"],
                    "status": [s["status"] for s in port["port_status"]],
                }
    if not ports:
        raise ValueError("Inventario vacío de recarga")
    return ports


def differences(points, feed):
    a, b = index(points), index(feed)
    return {
        "ports": len(a),
        "statuses": len(b),
        "unmatched": [
            {"id": key, "points": a.get(key), "feed": b.get(key)}
            for key in sorted(a.keys() | b.keys())
            if key not in a or key not in b or a[key]["status"] != b[key]["status"]
        ],
    }


def review(trace):
    body = EXTRACT.read_bytes()
    if digest(body) != CHECKSUM:
        raise ValueError("Contraste de puertos pendiente de revisión")
    data = json.loads(body)
    trace["sources"].update(data["sources"])
    for mismatch in data["unmatched"]:
        uid = mismatch["id"]
        pair = []
        for source, key in (("EV-POINTS", "points"), ("EV-STATUS", "feed")):
            item = mismatch[key]
            value = " / ".join(item["status"]) if item else None
            pair.append(side(source, uid, value) | {"updated": item["updated"] if item else None})
        issue = record("ev_coverage", "Recarga · cobertura de puertos", *pair, trace["sources"])
        a, b = (x["updated"] for x in pair)
        if a and b:
            new, old = sorted(
                pair, key=lambda x: datetime.fromisoformat(x["updated"]), reverse=True
            )
            issue["newest_update"] = (
                new["source"]
                if datetime.fromisoformat(new["updated"]) != datetime.fromisoformat(old["updated"])
                else None
            )
        trace["cases"]["EV-" + uid] = [issue]

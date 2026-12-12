"""Local command. Only synthetic examples carry reviewed rules."""

import argparse
import json
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, date, datetime

from services.ingestion.fetch import ROOT, version
from services.review.community import Community
from services.review.store import Ledger

from .engine import evaluate
from .model import Calendar, Profile, Rule, Segment, Use, Window, parse_local

PROFILES = {
    "visitante": Profile("car", badge="C"),
    "reparto": Profile("goods", badge="B", loading=True, authorized=True),
    "profesional": Profile("goods", badge="B"),
}
START = datetime(2026, 1, 1, tzinfo=UTC)
END = datetime(2027, 1, 1, tzinfo=UTC)
WEEK = frozenset(range(5))


def synthetic(kind: str) -> Segment:
    if kind == "dum":
        rules = (
            Rule("demo/dum", Use.LOADING, START, END, (Window(480, 1200, WEEK, True),), 30),
            Rule("demo/noche", Use.FREE, START, END, (Window(1200, 480),)),
        )
    elif kind == "pago":
        rules = (
            Rule(
                "demo/pago",
                Use.PAID,
                START,
                END,
                (Window(540, 840), Window(960, 1200)),
                120,
                (("C", 240), ("B", 300)),
            ),
            Rule("demo/pausa", Use.FREE, START, END, (Window(840, 960),)),
        )
    else:
        raise ValueError(f"Ejemplo desconocido: {kind}")
    return Segment(
        f"demo-{kind}",
        "synthetic-v1",
        rules,
        calendar=Calendar(date(2026, 1, 1), date(2027, 1, 1), frozenset({date(2026, 12, 25)})),
        reviewed=True,
        scope_confirmed=True,
    )


def audit_candidate(key: str) -> tuple[Segment, dict]:
    sha = version()
    db = ROOT / "Data/review/barcelona.sqlite3"
    if db.exists():
        with closing(Ledger(db)) as ledger:
            latest = ledger.latest()
            if latest:
                sha = latest["version"]
    path = ROOT / "Data/derived/BCN" / sha[:12] / "tramos.geojson"
    layer = json.loads(path.read_bytes())
    if not key.isdecimal() or layer["version"] != sha:
        raise ValueError("ID o versión no válidos")
    found = next(
        (f["properties"] for f in layer["features"] if f["properties"]["ID_TRAM"] == key), None
    )
    # No public data can cross the review boundary via this command.
    holds = ()
    tasks = []
    if db.exists() and found:
        with closing(Ledger(db)) as ledger:
            holds = ledger.holds(key, sha)
            if "REVIEW_VERSION_MISMATCH" not in holds:
                tasks = [
                    task for task in Community(ledger).tasks("", key) if task["segment"] == key
                ]
    segment = Segment(
        key, sha, covered=found is not None and "AREA_PAUSED" not in holds, review_holds=holds
    )
    info = {
        "fuente": layer["attribution"],
        "revision_pendiente": holds,
        "comprobaciones": tasks,
        "incidencias": found["incidencias"] if found else None,
    }
    trace_path = path.with_name("discrepancias.json")
    if info["incidencias"] and trace_path.exists():
        trace = json.loads(trace_path.read_bytes())
        if trace["version"] != sha:
            raise ValueError("El registro de discrepancias pertenece a otro inventario")
        issues = trace["cases"][key]
        info["discrepancias"] = issues
        info["fuentes"] = {
            side["source"]: trace["sources"][side["source"]]
            for issue in issues
            for side in (issue["left"], issue["right"])
            if side
        }
    return segment, info


def main():
    parser = argparse.ArgumentParser(description="Simulación local de ParkAgent")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", choices=["dum", "pago"], help="Reglas ficticias")
    source.add_argument("--tramo", help="ID de la auditoría sin reglas aprobadas")
    parser.add_argument("--perfil", choices=PROFILES, required=True)
    parser.add_argument(
        "--llegada", required=True, help="Hora local con desfase, p. ej. 2026-12-14T08:00+01:00"
    )
    parser.add_argument("--salida", required=True)
    args = parser.parse_args()
    try:
        if args.demo:
            segment = synthetic(args.demo)
            info = {"aviso": "Simulación ficticia. Sin validez en la calle."}
        else:
            segment, info = audit_candidate(args.tramo)
        decision = evaluate(
            segment,
            PROFILES[args.perfil],
            parse_local(args.llegada, segment.timezone),
            parse_local(args.salida, segment.timezone),
        )
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))
    print(
        json.dumps(
            {**info, **asdict(decision)}, ensure_ascii=False, indent=2, default=datetime.isoformat
        )
    )


if __name__ == "__main__":
    main()

"""Sync an audit into a persistent review queue or start the local workbench."""

import argparse
import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from threading import Thread

from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import catalog

from . import policy
from .store import DEFAULT_DB, Ledger
from .web import make_server


def prepare_demo(path, base):
    with closing(Ledger(path)) as demo:
        if demo.latest():
            return
        demo.sync(base)
        case = demo.detail("BCN:8999:dum_text")
        demo.moderate(case["id"], case["revision"], "request")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("sync", "summary", "serve", "demo"))
    parser.add_argument("--db", type=Path)
    parser.add_argument("--base", type=Path, help="Directorio de auditoría con el corte completo")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Actualizar datos abiertos cada mañana y tarde con la web en marcha",
    )
    parser.add_argument("--community-only", action="store_true")
    parser.add_argument("--open", action="store_true", help="Abrir la web local al arrancar")
    args = parser.parse_args()
    if args.refresh and (args.command != "serve" or args.community_only or args.db or args.base):
        parser.error("--refresh es exclusivo del servidor de trabajo local")
    simulation = args.command == "demo"
    if simulation:
        if args.db or args.base:
            parser.error("La demostración usa su propia base y el corte de referencia")
        args.db = DEFAULT_DB.with_name("simulacion.sqlite3")
        prepare_demo(args.db, ROOT / "Data/derived/BCN" / version()[:12])
    else:
        args.db = args.db or DEFAULT_DB
    with closing(Ledger(args.db)) as ledger:
        if args.command == "sync" or args.base or not ledger.latest():
            ledger.sync(args.base or ROOT / "Data/derived/BCN" / version()[:12])
        if args.command in ("serve", "demo", "sync") and not ledger.latest(True):
            ledger.sync_parking(catalog()[1])
        if not args.community_only:
            policy.refresh(ledger)
        queue = ledger.queue()
        print(
            json.dumps(
                {
                    "snapshot": dict(ledger.latest()),
                    "states": Counter(c["state"] for c in queue),
                    "schedules": Counter(c["question"]["kind"] for c in queue if c["question"]),
                    "field_candidates": sum(c["can_ask"] for c in queue),
                },
                indent=2,
            ),
            flush=True,
        )
    if args.command in ("serve", "demo"):
        with make_server(args.db, args.port, args.community_only, simulation) as server:
            suffix = "comunidad" if args.community_only else ""
            url = f"http://127.0.0.1:{server.server_port}/{suffix}"
            print(url, flush=True)
            if args.refresh:
                from services.delivery.update import refresh_while_open

                Thread(target=refresh_while_open, args=(args.db,), daemon=True).start()
            if args.open:
                import webbrowser

                Thread(target=webbrowser.open, args=(url,), daemon=True).start()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()

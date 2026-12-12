"""Invented examples. Used solely in tests and the temporary browser database."""

import argparse
import json
from contextlib import closing, contextmanager
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from services.ingestion.area import PUBLIC
from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import CUT, catalog
from services.review.store import Ledger
from services.review.web import make_server
from tests import seed_clock
from tests.synthetic_stays import SyntheticCity


def examples():
    # Coordinates are from B11. The product, prices and choice of entrances are synthetic.
    rows = {r["id"][2:]: r for r in json.loads((CUT / "inventario.json").read_bytes())}

    def rate(minute, hour, doors=()):
        return {
            "publisher": "Ejemplo",
            "url": "https://example.invalid/",
            "observed": "2026-12-12T10:00:00+00:00",
            "minute_eur": minute,
            "hour_cents": hour,
            "height_cm": 187,
            "entrances": list(doors),
        }

    addresses = rows["93308083222"]["addresses"]
    entries = {
        "93308083222": rate("0.051234", 310, [addresses[i]["text"] for i in [1, 0]]),
        "92086029366": rate("0.04", 240),
        "93245161339": rate("0.09", 540),
        "95075101607": rate("0.09", 540, ["Carrer de Prova 123"]),
    }
    return json.dumps({"entries": entries, "product": "rotation", "vehicle": "car"}).encode()


@contextmanager
def fixtures():
    example = {"A": 220, "B": 220}
    fake = {
        **PUBLIC,
        "base_cents": {"AZL": example, "VM": example},
        "extra_cents": {"ECO": 0, "C": 110, "B": 220, "none": 330},
        "zero_cents": {zone: {"A": 110, "B": 110} for zone in ("AZL", "VM")},
        "holidays": {"2026": ["12-25"], "2027": ["01-01"]},
    }
    with (
        patch("services.ingestion.parking.operator_bytes", return_value=examples()),
        patch("services.app.prices.AREA", fake),
        patch("services.review.web.City", SyntheticCity),
    ):
        yield


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open-data", action="store_true")
    public = parser.parse_args().open_data
    port = 8773 if public else 8772
    source = (
        patch(
            "services.ingestion.parking.operator_bytes",
            return_value=b'{"vehicle":"car","product":"rotation","entries":{}}',
        )
        if public
        else fixtures()
    )
    with (
        TemporaryDirectory() as work,
        source,
        patch("services.review.web.Ledger", partial(Ledger, clock=seed_clock)),
    ):
        path = Path(work) / "simulation.sqlite3"
        with closing(Ledger(path, clock=seed_clock)) as db:
            db.sync(ROOT / "Data/derived/BCN" / version()[:12])
            db.sync_parking(catalog()[1])
        with make_server(path, port, simulation=True) as server:
            print(f"Simulación · http://127.0.0.1:{port}/", flush=True)
            server.serve_forever()

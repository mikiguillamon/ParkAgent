"""Invented examples. Used solely in tests and the temporary browser database."""

import json
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from services.ingestion.fetch import ROOT, version
from services.ingestion.parking import CUT, catalog
from services.review.store import Ledger
from services.review.web import make_server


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
    rates = {"0": 110, "ECO": 220, "C": 330, "B": 440, "none": 550}
    tariff = {"url": "https://example.invalid/", "A": rates, "B": rates}
    fake = {
        "AZL": tariff,
        "VM": tariff,
        "observed": "2026-12-12",
        "holidays": {"2026": ["12-25"], "2027": ["01-01"]},
    }
    with (
        patch("services.ingestion.parking.operator_bytes", return_value=examples()),
        patch("services.app.prices.AREA", fake),
    ):
        yield


if __name__ == "__main__":
    with TemporaryDirectory() as work, fixtures():
        path = Path(work) / "simulation.sqlite3"
        with closing(Ledger(path)) as db:
            db.sync(ROOT / "Data/derived/BCN" / version()[:12])
            db.sync_parking(catalog()[1])
        with make_server(path, 8772, simulation=True) as server:
            print("Simulación · http://127.0.0.1:8772/", flush=True)
            server.serve_forever()

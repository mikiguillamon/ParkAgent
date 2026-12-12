"""Published AMB station points, never a live count, an entrance or a free tariff."""

import json
from hashlib import sha256
from pathlib import Path

DATA = Path(__file__).with_name("interchange.json")
CHECKSUM = "3c4d0fe0ef5758ade046479163aa48d5523e38464b1b4bf433fc89eb93424705"
LAYER = "https://geoportal.amb.cat/geoserveis/rest/services/aparcaments_intercanvi/MapServer/0"
DOWNLOAD = LAYER + "/query?where=1%3D1&outFields=%2A&outSR=4326&f=geojson"


def interchange(path=DATA):
    """Keep the original GeoJSON intact. A replacement needs review, including the IDs."""
    data = path.read_bytes()
    if sha256(data).hexdigest() != CHECKSUM:
        raise ValueError("Revisar el catálogo y los identificadores de intercambio de AMB")
    places = []
    for feature in json.loads(data)["features"]:
        props = feature["properties"]
        places.append(
            {
                "id": str(props["OBJECTID"]),
                "name": props["NOM_ESTACI"].strip(),
                "address": props["DESC_CORRE"],
                "capacity": props["CAPACITAT"],
                "coords": feature["geometry"]["coordinates"],
                "kind": "pr",
            }
        )
    return {
        "code": "AMB",
        "name": "AMB · P+R",
        "source": "Àrea Metropolitana de Barcelona · CC-BY 4.0 amb.cat",
        "url": LAYER,
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "retrieved_at": "2026-12-12T18:20:12Z",
        "conditions_url": "https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/"
        "zones-d-estacionament/aparcaments-d-intercanvi-p-r/condicions-d-us",
        "sha256": CHECKSUM,
        "places": places,
    }

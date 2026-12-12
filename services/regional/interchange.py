"""Published AMB station points, never a live count, an entrance or a free tariff."""

import json
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

DATA = Path(__file__).with_name("interchange.json")
CHECKSUM = "3c4d0fe0ef5758ade046479163aa48d5523e38464b1b4bf433fc89eb93424705"
LAYER = "https://geoportal.amb.cat/geoserveis/rest/services/aparcaments_intercanvi/MapServer/0"
DOWNLOAD = LAYER + "/query?where=1%3D1&outFields=%2A&outSR=4326&f=geojson"
CAPABILITIES = (
    "https://geoportal.amb.cat/geoserveis/services/aparcaments_intercanvi/"
    "MapServer/WFSServer?SERVICE=WFS&REQUEST=GetCapabilities"
)
ATTRIBUTION = "CC-BY 4.0 amb.cat"
AMB = {
    "code": "AMB",
    "name": "AMB · P+R",
    "source": f"Producte derivat de {ATTRIBUTION} · Àrea Metropolitana de Barcelona",
    "url": LAYER,
    "download": DOWNLOAD,
    "license": "CC BY 4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "conditions_url": "https://www.amb.cat/es/web/mobilitat/mobilitat-sostenible/"
    "zones-d-estacionament/aparcaments-d-intercanvi-p-r/condicions-d-us",
}


def check_terms(raw):
    """The WFS service publishes the attribution for this AMB service."""
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("Metadatos de AMB inesperados")
    root = ElementTree.fromstring(raw)
    rules = root.findall("{*}ServiceIdentification/{*}AccessConstraints")
    if root.tag.split("}")[-1] != "WFS_Capabilities" or [r.text for r in rules] != [ATTRIBUTION]:
        raise ValueError("Revisar las condiciones de AMB")


def stations(data):
    if (
        data["type"] != "FeatureCollection"
        or data.get("exceededTransferLimit")
        or not isinstance(data["features"], list)
        or not data["features"]
    ):
        raise ValueError("Capa de intercambio incompleta")
    seen = set()
    for feature in data["features"]:
        props, geometry = feature["properties"], feature["geometry"]
        uid, capacity = props["OBJECTID"], props["CAPACITAT"]
        coords = geometry["coordinates"]
        if (
            feature["type"] != "Feature"
            or type(uid) is not int
            or uid <= 0
            or uid in seen
            or type(feature["id"]) is not int
            or uid != feature["id"]
            or type(capacity) is not int
            or capacity <= 0
            or any(
                not isinstance(props[k], str) or not props[k].strip()
                for k in ("NOM_ESTACI", "DESC_CORRE")
            )
            or geometry["type"] != "Point"
            or not isinstance(coords, list)
            or len(coords) != 2
            or not all(type(v) in (float, int) for v in coords)
            or not (1.8 < coords[0] < 2.4 and 41.2 < coords[1] < 41.6)
        ):
            raise ValueError("Estación de intercambio incorrecta")
        seen.add(uid)
        yield {
            "id": str(uid),
            "name": props["NOM_ESTACI"].strip(),
            "address": props["DESC_CORRE"].strip(),
            "capacity": capacity,
            "coords": coords,
            "kind": "pr",
        }


def interchange(path=DATA):
    """Keep the original GeoJSON intact. A replacement needs review, including the IDs."""
    data = path.read_bytes()
    if sha256(data).hexdigest() != CHECKSUM:
        raise ValueError("Revisar el catálogo y los identificadores de intercambio de AMB")
    places = list(stations(json.loads(data)))
    return {
        **AMB,
        "retrieved_at": "2026-12-12T18:20:12Z",
        "sha256": CHECKSUM,
        "features": len(places),
        "places": places,
    }

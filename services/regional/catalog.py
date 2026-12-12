"""Observations from the regional feeds. Never inputs to Barcelona's rules or prices."""

import json
import subprocess
from datetime import UTC
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import shape

from services.ingestion.fetch import digest

from .interchange import AMB, CAPABILITIES, check_terms, stations

CATALOG = Path(__file__).with_name("places.json")
PIN = "e310a096ab06e49e911441275cde144e7ba617fa8fa85394d64f7d9702d8f40d"
GIRONA = {
    "code": "GIR",
    "name": "Girona",
    "source": "Ajuntament de Girona · UMAT · Aparcaments",
    "url": "https://umat.girona.cat/apps/api/descarrega/items/184/",
    "license": "Domini públic",
    "license_url": "https://umat.girona.cat/legal.html",
    "download": "https://terra.girona.cat/geoserver/mapa/wms?SERVICE=WFS&typeName=mapa%3Aaparcament"
    "&TRANSPARENT=TRUE&request=GetFeature&maxFeatures=5000&outputFormat=application/json",
}
VIGO = {
    "code": "VGO",
    "name": "Vigo",
    "source": "Concello de Vigo · Datos en tiempo real de ocupación de parkings en la ciudad",
    "url": "https://datos-ckan.vigo.org/dataset/t-parking-real",
    "license": "ODC-By 1.0",
    "license_url": "https://opendatacommons.org/licenses/by/1-0/",
    "download": "https://datos.vigo.org/data/trafico/parkings-ocupacion.json",
    "resource": "688617de-f51a-4253-9feb-929a7ca7d3e5",
    "metadata_modified": "2026-11-06T12:48:56.935699",
}


ENDPOINTS = {
    GIRONA["download"]: (2_000_000, 20, b"application/json"),
    VIGO["download"]: (32_768, 4, b"application/json"),
    AMB["download"]: (65_536, 20, b"application/geo+json"),
    CAPABILITIES: (524_288, 20, b"text/xml"),
}


def _download(url):
    size, timeout, mime = ENDPOINTS[url]
    output = subprocess.run(
        [
            "curl",
            "-q",
            "--silent",
            "--fail",
            "--proto",
            "=https",
            "--connect-timeout",
            str(min(8, timeout // 2)),
            "--max-time",
            str(timeout),
            "--max-filesize",
            str(size),
            "--write-out",
            "\\n%{http_code} %{content_type}",
            url,
        ],
        stdout=subprocess.PIPE,
        timeout=timeout + 1,
        check=True,
    ).stdout
    raw, _, info = output.rpartition(b"\n")
    if info.split(b";")[0].strip().lower() != b"200 " + mime or not 0 < len(raw) <= size:
        raise ValueError("Formato o tamaño inesperado")
    return raw


def fetch(city):
    """Fixed HTTPS endpoints only, no redirects, proxy credentials or client parameters."""
    if city not in (GIRONA, VIGO, AMB):
        raise ValueError("Origen desconocido")
    if city == AMB:
        check_terms(_download(CAPABILITIES))
    return _download(city["download"])


def _girona(data):
    if (
        data["type"] != "FeatureCollection"
        or data["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::25831"
        or not 0 < len(data["features"]) == data["numberMatched"] == data["numberReturned"] < 5000
        or data["totalFeatures"] != data["numberMatched"]
    ):
        raise ValueError("Capa de Girona incompleta o proyección desconocida")
    mapper = Transformer.from_crs(25831, 4326, always_xy=True)
    seen = set()
    for feature in data["features"]:
        p = feature["properties"]
        uid = p["objectid"]
        if type(uid) is not int or uid in seen or feature["id"] != f"aparcament.{uid}":
            raise ValueError("Identificador de Girona ausente o repetido")
        seen.add(uid)
        # Positive allowlist. Exclude permits, reserved uses and uncertain profiles.
        match p["tipus"], p["prioritat"].lower(), p["cost"], p["regulat"], p["titular"]:
            case "Grans bosses", "general", "Gratuït", "no", "públic":
                kind = "lot"
            case "Aparcament subterrani" | "Aparcament superficie", "general", "Pagament", "si", _:
                kind = "garage"
            case "Aparcament zona blava", "general", "Pagament", "si", "públic":
                kind = "blue"
            case "Aparcament zona verda", "preferència residents", "Pagament", "si", "públic":
                kind = "green"
            case _:
                continue
        area = shape(feature["geometry"])
        if area.geom_type != "MultiPolygon" or area.is_empty or not area.is_valid:
            raise ValueError("Polígono incorrecto")
        point = area.representative_point()
        lon, lat = mapper.transform(point.x, point.y)
        if not (2.78 < lon < 2.90 and 41.92 < lat < 42.03):
            raise ValueError("Fuera del ámbito de Girona")
        address = " ".join((p["carrer"].strip(), p["numero"].strip())).strip()
        capacity = p["places"]
        if not address or (capacity is not None and (type(capacity) is not int or capacity <= 0)):
            raise ValueError("Dirección o capacidad incorrecta")
        yield {
            "id": str(uid),
            "name": p["identifica"].strip() or address,
            "address": address,
            "kind": kind,
            "capacity": capacity,
            "coords": [round(lon, 6), round(lat, 6)],
        }


def vigo_place(row):
    uid, source_id = row["id_parking"], row["id"]
    lon, lat = row["lon"], row["lat"]
    if (
        type(uid) is not int
        or type(source_id) is not int
        or not (uid > 0 and source_id > 0)
        or not (-8.85 < lon < -8.60 and 42.13 < lat < 42.31)
        or not isinstance(row["nombre"], str)
        or not row["nombre"].strip()
    ):
        raise ValueError("Registro de Vigo incorrecto")
    return {
        "id": str(uid),
        "source_id": str(source_id),
        "name": row["nombre"],
        "address": "",
        "kind": "garage",
        "coords": [lon, lat],
        # totalplazas changes across readings. Only display it alongside the same count.
        "capacity": None,
    }


def extract(city, raw, retrieved):
    data = json.loads(raw)
    if city == GIRONA:
        places = list(_girona(data))
        count = data["numberMatched"]
    elif city == AMB:
        places = list(stations(data))
        count = len(places)
    elif city == VIGO and isinstance(data, list):
        places = [vigo_place(row) for row in data]
        count = len(data)
        if len({p["source_id"] for p in places}) != count:
            raise ValueError("Fila de Vigo repetida")
    else:
        raise ValueError("Fuente no reconocida")
    if not places or len({p["id"] for p in places}) != len(places) or retrieved.utcoffset() is None:
        raise ValueError("Inventario vacío, repetido o sin fecha de descarga")
    return {
        **city,
        "sha256": digest(raw),
        "retrieved_at": retrieved.astimezone(UTC).isoformat(),
        "features": count,
        "places": sorted(places, key=lambda p: p["id"]),
    }


def read_catalog(path=CATALOG):
    raw = path.read_bytes()
    if digest(raw) != PIN:
        raise ValueError("Revisar el catálogo regional antes de activarlo")
    return json.loads(raw)


def encode(cities):
    return json.dumps(cities, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()

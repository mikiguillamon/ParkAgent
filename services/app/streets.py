"""Pinned municipal street graph. Read the one vetted shape layout without extracting files."""

import argparse
import io
import json
import re
import struct
import zipfile

import shapely as geo
from pyproj import Transformer

from services.ingestion.fetch import PIN, archive, blob, digest, download, read_checked

GRAPH = PIN.with_name("callejero.json")
PREFIX = "BCN_GrafVial_Trams_ETRS89_SHP."
# Approximate local screen coordinates in metres, north up. Not cadastral precision.
ORIGIN = (2.16, 41.394)
SCALE = (83600, -111150)


def screen(lon, lat):
    return [round((lon - ORIGIN[0]) * SCALE[0], 1), round((lat - ORIGIN[1]) * SCALE[1], 1)]


def bounds(raw):
    values = [int(n) for n in re.findall(r"\d+", raw) if 0 < int(n) < 9999]
    return [min(values), max(values)] if values else []


def graph():
    meta = json.loads(GRAPH.read_bytes())
    with zipfile.ZipFile(io.BytesIO(read_checked(meta))) as z:
        if sum(item.file_size for item in z.infolist()) > 48 * 1024**2:
            raise ValueError("Callejero demasiado grande")
        dbf = z.read(PREFIX + "dbf")
        shp = z.read(PREFIX + "shp")
        if "ETRS_1989_UTM_Zone_31N" not in z.read(PREFIX + "prj").decode():
            raise ValueError("Proyección de callejero inesperada")
    count, offset, length = struct.unpack_from("<IHH", dbf, 4)
    if (count, offset, length) != (14831, 705, 574) or struct.unpack_from("<i", shp, 32)[0] != 3:
        raise ValueError("Revisar el formato del callejero")
    fields = {}
    cursor = 1
    for pos in range(32, offset - 1, 32):
        key = dbf[pos : pos + 11].split(b"\0")[0].decode()
        size = dbf[pos + 16]
        fields[key] = slice(cursor, cursor + size)
        cursor += size
    transform = Transformer.from_crs(25831, 4326, always_xy=True)
    pos = 100
    lines = []
    roads = []
    for i in range(count):
        row = dbf[offset + length * i : offset + length * (i + 1)]

        def col(key, row=row):
            return row[fields[key]].decode("utf-8").strip()

        number, words = struct.unpack_from(">ii", shp, pos)
        tag, nparts, n = struct.unpack_from("<i32xii", shp, pos + 8)
        if number != i + 1 or tag != 3 or nparts != 1 or n < 2 or 2 * words != 48 + n * 16:
            raise ValueError("Registro de callejero no válido")
        end = pos + 8 + 2 * words
        points = [
            screen(*xy)
            for xy in transform.itransform(struct.iter_unpack("<dd", shp[pos + 56 : end]))
        ]
        pos = end
        name = col("NVia_D") or col("NVia_E")
        if name == "-":
            name = ""
        major = (
            col("TVia_D") in {"Passeig", "Rambla", "Avinguda", "Gran Via", "Ronda", "Via"}
            or "Diagonal" in name
        )
        ranges = [
            bounds(col("Tram_Dret")),
            bounds(col("Tram_Esq")) if col("NVia_E") == name else [],
        ]
        roads.append([name, points, int(major), ranges])
        if points[0] != points[-1]:
            lines.append(points)
    network = geo.node(geo.MultiLineString(lines))
    # Approximate blocks between road axes. Insets are a visual convention only.
    blocks = []
    for shape in geo.get_parts(geo.polygonize(geo.get_parts(network))):
        if not 1400 < shape.area < 230000:
            continue
        for inner in geo.get_parts(
            shape.buffer(-10, join_style="mitre").buffer(-6).buffer(6, quad_segs=1)
        ):
            if inner.is_empty or inner.area < 300:
                continue
            rings = [[[round(x, 1), round(y, 1)] for x, y in inner.exterior.coords]]
            for center in geo.get_parts(inner.buffer(-19, join_style="mitre")):
                if not center.is_empty and center.area > 280:
                    rings.append([[round(x, 1), round(y, 1)] for x, y in center.exterior.coords])
            blocks.append(rings)
    return roads, blocks, meta


def restore():
    meta = json.loads(GRAPH.read_bytes())
    if not blob(meta["sha256"]).exists():
        body = download(meta["url"], "zip")
        if digest(body) != meta["sha256"]:
            raise ValueError("El callejero municipal ha cambiado. Revisar la distribución.")
        archive(body)
    read_checked(meta)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", required=True)
    parser.parse_args()
    restore()

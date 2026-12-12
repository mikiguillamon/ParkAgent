"""BCN CSV contracts and comparisons. Never extract a ZIP into the filesystem."""

import csv
import io
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from .fetch import MAX_BYTES, SERIES, digest, read_checked

FIELDS = {
    "B01": "ID_TRAM UTM_IX UTM_FX UTM_IY UTM_FY LATITUD_I LONGITUD_I LATITUD_F LONGITUD_F "
    "ID_TARIFA ID_HORARIO ID_TARIFA1 ID_HORARIO1 TIPUS_TRAM ADREÇA COLOR_RGB PLACES",
    "B02": "ID_HORARI CODI_HORARI DESCRIPCIO DESC_CURTA INCLUS_FESTIUS PARQUING_SOLS_DINS_HORARI",
    "B03": "ID_TARIFA ID_TIPUS_CONFIGURACIO ID_TIPUS_TARIFA CODI_TARIFA TIPUS_FRACCIO TEMPS_MAXIM "
    "TEMPS_MINIM DESCRIPCIO DESC_CURTA IMPORT_FRACCIO IMPORT_MAXIM",
    "BCN-COL": "COLORS pCOLOR RGB",
}
ATTRS = FIELDS["B01"].split()[9:]
COORDS = FIELDS["B01"].split()[1:9]


def unpack(body: bytes, expected: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        if len(z.infolist()) != 1:
            raise ValueError("Se esperaba un único CSV")
        info = z.infolist()[0]
        if (
            info.filename != expected
            or Path(expected).name != expected
            or "\\" in expected
            or not expected.lower().endswith(".csv")
            or info.flag_bits & 1
            or not 0 < info.file_size <= min(MAX_BYTES, 150 * info.compress_size)
        ):
            raise ValueError(f"CSV inesperado o inseguro: {info.filename}")
        return z.read(info)


def parse_csv(body: bytes, key: str) -> list[dict]:
    reader = csv.reader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
    fields = next(reader, [])
    if fields != FIELDS[key].split():
        raise ValueError(f"Cambio de esquema en {key}: {fields}")
    rows = [dict(zip(fields, (v.strip() for v in row), strict=True)) for row in reader]
    if not rows or any(not r[fields[0]] for r in rows):
        raise ValueError(f"Tabla vacía o falta identificador en {key}")
    return rows


def profile(rows: list[dict]) -> dict:
    report = {}
    for name in rows[0]:
        counts = Counter(row[name] for row in rows)
        report[name] = {
            "empty": counts.pop("", 0),
            "distinct": len(counts),
            "examples": list(counts)[:3],
        }
    return report


def group_by_id(rows: list[dict]) -> dict:
    result = defaultdict(list)
    for row in rows:
        result[row["ID_TRAM"]].append(row)
    return dict(result)


def index_unique(rows: list[dict], field: str) -> dict:
    index = {r[field]: r for r in rows}
    if len(index) != len(rows):
        raise ValueError(f"Clave ambigua: {field}")
    return index


def changes(old: dict, new: dict) -> dict:
    return {
        "added": len(new.keys() - old.keys()),
        "removed": len(old.keys() - new.keys()),
        "changed": sum(old[k] != new[k] for k in old.keys() & new.keys()),
    }


def signatures(groups: dict, fields: list[str]) -> dict:
    return {
        key: sorted(tuple(row[f] for f in fields) for row in parts) for key, parts in groups.items()
    }


def load_series(files: list[dict]) -> tuple[dict, list[dict]]:
    periods = defaultdict(dict)
    for item in files:
        key, period = item["source_id"], item["period"]
        if key in SERIES:
            if key in periods[period]:
                raise ValueError(f"Distribución repetida: {period} {key}")
            periods[period][key] = item
    if len(periods) < 2:
        raise ValueError("Histórico insuficiente")
    history = []
    previous = None
    for period, items in sorted(periods.items()):
        if items.keys() != SERIES.keys():
            raise ValueError(f"Corte incompleto: {period}")
        report = {"period": period, "tables": {}}
        tables = {}
        for key, item in items.items():
            body = unpack(read_checked(item), item["name"][:-4])
            tables[key] = parse_csv(body, key)
            report["tables"][key] = {
                "csv_sha256": digest(body),
                "rows": len(tables[key]),
                "bom": body.startswith(b"\xef\xbb\xbf"),
            }
        groups = group_by_id(tables["B01"])
        report["ids"] = len(groups)
        current = {
            "geometry": signatures(groups, COORDS),
            "attributes": {k: set(v) for k, v in signatures(groups, ATTRS).items()},
            "schedules": index_unique(tables["B02"], "ID_HORARI"),
            "tariffs": index_unique(tables["B03"], "ID_TARIFA"),
        }
        if previous is not None:
            report["diff"] = {k: changes(previous[k], v) for k, v in current.items()}
        previous = current
        history.append(report)
    return tables, history

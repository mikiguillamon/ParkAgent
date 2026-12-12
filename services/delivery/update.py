"""One private update job. Prepare immutable inputs, validate in isolation and publish atomically."""

import argparse
import fcntl
import json
import shutil
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from services.app.planner import City
from services.ingestion import audit, dum, fetch, parking, street, street_sources
from services.ingestion.fetch import CHECK, HOST, PIN, ROOT, archive, digest
from services.ingestion.tables import load_series
from services.review.store import DEFAULT_DB, Ledger, encode

DERIVED = ROOT / "Data/derived/BCN"
UPDATES = ROOT / "Data/updates"
ZONE = ZoneInfo("Europe/Madrid")


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return path


def verify_size(new, old, name):
    if not new or not old or new < 0.90 * old or new > 1.25 * old:
        raise ValueError(f"Cambio de cobertura en {name}. Revisar antes de activar")


def b11(directory):
    previous = read(parking.CUT / "b11.json")
    raw = fetch.download(fetch.API + previous["name"], "json")
    meta = json.loads(raw)["result"]
    fetch.check_terms(meta, "B11")
    if meta["name"] != previous["name"] or meta["state"] != "active":
        raise ValueError("Ficha B11 inesperada")
    [r] = [
        x
        for x in meta["resources"]
        if x["state"] == "active" and x["name"] == previous["files"][1]["name"]
    ]
    url = f"{HOST}/dataset/{UUID(meta['id'])}/resource/{UUID(r['id'])}/download"
    if r["url"] != url or r.get("token_required") == "Yes":
        raise ValueError("Acceso B11 pendiente de revisión")
    body = fetch.download(url, "json", limit=48 * 1024 * 1024)
    item = {k: r[k] for k in ("name", "url", "created", "last_modified", "id")}
    item.update(
        catalog_size=int(r["size"]),
        size=len(body),
        sha256=archive(body),
        retrieved_at=datetime.now(UTC).isoformat(),
        effective_at=None,
    )
    write(
        directory / "b11.json",
        previous
        | {
            "publisher": meta["author"],
            "catalog_modified": meta["metadata_modified"],
            "metadata_sha256": archive(raw),
            "files": [item],
        },
    )
    (directory / "inventario.json").write_bytes(parking.extract(directory))
    # This optional input is only present on the workstation. Never contact operators.
    local = ROOT / "Data/private/BCN/operadores.json"
    if not local.exists():
        local = parking.CUT / "operadores.json"
    if local.exists():
        shutil.copyfile(local, directory / "operadores.json")


def gather(previous, weekly, work):
    old = previous / "inputs"
    if weekly or not old.is_dir():
        source = fetch.discover()
        via = {}
    else:
        source = read(old / "fuentes.json")
        via = read(old / "via.json")["files"]
    if any(source["unmatched_periods"].values()):
        raise ValueError("Trimestre AREA incompleto")
    for x in source["sources"].values():
        if x["license_expression"] != "CC-BY-4.0":
            raise ValueError("Revisar licencia AREA")
    districts = next(x for x in source["files"] if x["source_id"] == "BCN-BAR")
    reference = next(x for x in read(PIN)["files"] if x["source_id"] == "BCN-BAR")
    if districts["sha256"] != reference["sha256"]:
        raise ValueError("Cambio en límites municipales")
    tables, history = load_series(source["files"])
    last = history[-1]
    pinned = read(PIN.with_name("metricas.json"))["history"][-1]
    if last["tables"]["B03"]["csv_sha256"] != pinned["tables"]["B03"]["csv_sha256"]:
        raise ValueError("Cambio en la tabla de tarifas. Revisar la correspondencia de distintivos")
    if last["period"] < read(previous / "metricas.json")["history"][-1]["period"]:
        raise ValueError("Retroceso del trimestre AREA")
    verify_size(last["ids"], pinned["ids"], "tramos")
    area = write(work / "fuentes.json", source)
    feeds = {k: dum.collect(k) for k in dum.FEEDS}
    comparison = dum.compare(tables, feeds)
    verify_size(comparison["matched"], read(CHECK)["comparison"]["matched"], "DUM")
    contrast = write(
        work / "dum.json",
        {"base_sha256": digest(area.read_bytes()), "feeds": feeds, "comparison": comparison},
    )
    for key in street_sources.SOURCES:
        if key == "B10" or key not in via:
            via[key] = street_sources.collect(key)
    for entry in via.values():
        if entry["license_expression"] != "CC-BY-4.0":
            raise ValueError("Licencia de vía pública pendiente")
    streets = write(
        work / "via.json", {"adapter": "bcn-street-1", "status": "observations_only", "files": via}
    )
    return area, contrast, streets


def work_cases(base, layer_path):
    """The intersection is a reason for review. It does not imply a parking ban."""
    trace = read(base / "discrepancias.json")
    features = read(base / "tramos.geojson")
    summary = read(base / "metricas.json")
    evidence = read(layer_path / "evidencias.json")
    trace["sources"]["B10"] = evidence["sources"]["B10"]
    count = 0
    for feature in features["features"]:
        row = feature["properties"]
        uid = row["ID_TRAM"]
        works = [x for x in evidence["by_segment"][uid]["works"] if x["intersects"]]
        if not works:
            continue
        works.sort(key=lambda x: x["id"])
        issue = {
            "issue": "work_intersection",
            "field": "Posible afección por obras",
            "newest_reference": None,
            "left": {
                "source": "B01",
                "record_id": uid,
                "value": f"{row['TIPUS_TRAM']} · {row.get('ADREÇA') or uid} · lado sin confirmar",
            },
            "right": {
                "source": "B10",
                "record_id": ", ".join(x["id"] for x in works),
                "value": " / ".join(f"{x['name']} ({x['start']} – {x['end']})" for x in works),
            },
        }
        a, b = [trace["sources"][k]["reference"] for k in ("B01", "B10")]
        if a and b and a != b:
            issue["newest_reference"] = "B01" if a > b else "B10"
        trace["cases"].setdefault(uid, []).append(issue)
        if not row["incidencias"]:
            summary["flagged_ids"] += 1
        row["incidencias"] = ", ".join(filter(None, [row["incidencias"], issue["issue"]]))
        count += 1
    if count:
        summary["issues_by_id"]["work_intersection"] = count
    for name, obj in [
        ("tramos.geojson", features),
        ("discrepancias.json", trace),
        ("metricas.json", summary),
    ]:
        (base / name).write_text(encode(obj))
    return count


def fingerprint(files, day, park_dir):
    base, contrast, via = map(read, files)
    items = [x["sha256"] for x in base["files"]]
    for group in (contrast["feeds"], via["files"]):
        items.extend(group[k]["sha256"] for k in sorted(group))
    # B11 generates calendar metadata even for unmodified establishments.
    items.extend(
        [
            day.isoformat(),
            digest((park_dir / "inventario.json").read_bytes()),
            digest(parking.operator_bytes(park_dir)),
        ]
    )
    return digest(encode(items).encode())


def backup(ledger, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as copy:
        ledger.db.backup(copy)
        if copy.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Copia de revisiones incompleta")


def prepare(ledger, weekly, day, scratch, info):
    current = ledger.latest()
    previous = DERIVED / current["version"][:12]
    park_dir = parking.active_directory(ledger)
    old = parking.catalog(park_dir)[1]
    inputs = scratch / "inputs"
    inputs.mkdir()
    info["stage"] = "municipal"
    files = gather(previous, weekly, inputs)
    area, contrast, via = files
    observed = date.fromisoformat(read(contrast)["comparison"]["date"][:10])
    if (
        observed > day
        or observed < date.fromisoformat(current["observed"])
        or day - observed > timedelta(days=7)
    ):
        raise ValueError("Día de observación DUM fuera del intervalo esperado")
    info["observed"] = observed.isoformat()
    if weekly:
        info["stage"] = "B11"
        proposed = scratch / day.isoformat()
        proposed.mkdir()
        b11(proposed)
        if (proposed / "inventario.json").read_bytes() != (
            park_dir / "inventario.json"
        ).read_bytes() or parking.operator_bytes(proposed) != parking.operator_bytes(park_dir):
            park_dir = proposed
    parks, trace, _ = parking.catalog(park_dir)
    verify_size(len(parks), old["metrics"]["public"], "recintos")
    verify_size(len(parks), 478, "recintos de referencia")
    signature = fingerprint(files, day, park_dir)
    if (previous / "inputs/signature").exists() and (
        previous / "inputs/signature"
    ).read_text() == signature:
        return "unchanged"
    (inputs / "signature").write_text(signature)
    info["stage"] = "audit"
    base = scratch / "candidate"
    audit.run(area, contrast, base)
    layer = base / "via" / f"{day}-{digest(via.read_bytes())[:12]}"
    report = street.run(via, day, base, layer, area_manifest=area, contrast=contrast)
    reference = read(PIN.with_name("resumen-via-publica.json"))
    for name, value in report["inventory"].items():
        verify_size(value["rows"], reference["inventory"][name]["rows"], name)
    info["intersections"] = work_cases(base, layer)
    info["stage"] = "simulation"
    city = City(base, park_dir)
    verify_size(len(city.addresses), 10469, "tramos visibles")
    if not city.street_date or not city.evidence or len(city.map_data["areas"]) != 73:
        raise ValueError("Falta contexto espacial")
    with closing(Ledger(scratch / "simulation.sqlite3")) as test:
        test.sync(base, paired_parking=trace)
        ids = [next(iter(city.addresses)), next(iter(parks))]
        for profile in ("visitor", "delivery"):
            results = city.compare(
                test,
                {
                    "ids": ",".join(ids),
                    "profile": profile,
                    "authorized": False,
                    "badge": "C",
                    "version": city.version,
                    "parking_version": city.parking_version,
                    "start": f"{day}T10:00",
                    "end": f"{day}T11:00",
                },
            )
            if set(ids) != results.keys():
                raise ValueError("Comparación incompleta")
    inputs.rename(base / "inputs")
    # Installation on the same filesystem precedes the single commit. Orphans are inert.
    info["stage"] = "publish"
    if park_dir.parent == scratch:
        dest = UPDATES / "parkings" / trace["version"] / day.isoformat()
        dest.parent.mkdir(parents=True, exist_ok=True)
        park_dir.rename(dest)
    final = DERIVED / city.version[:12]
    base.rename(final)
    backup(ledger, Path(info["backup"]))
    ledger.sync(final, paired_parking=trace)
    return "activated"


def run(database, weekly=False):
    database = Path(database).resolve()
    directory = database.parent / (database.name + ".jobs")
    directory.mkdir(parents=True, exist_ok=True)
    UPDATES.mkdir(parents=True, exist_ok=True)
    with (UPDATES / "update.lock").open("a") as lock, closing(Ledger(database)) as ledger:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not ledger.latest() or not ledger.latest(True):
            raise ValueError("Inicializa la aplicación antes de actualizar")
        now = datetime.now(UTC)
        previous = read(directory / "last.json") if (directory / "last.json").exists() else {}
        weekly = (
            weekly
            or not previous.get("weekly_ok")
            or (
                now.astimezone(ZONE).date()
                - datetime.fromisoformat(previous["weekly_ok"]).astimezone(ZONE).date()
            ).days
            >= 7
        )
        info = {
            **previous,
            "started": now.isoformat(),
            "stage": "starting",
            "weekly": weekly,
            "status": "running",
        }
        for key in ("error", "ended", "cleanup_pending"):
            info.pop(key, None)

        def save():
            write(directory / "tmp.json", {k: v for k, v in info.items() if k != "backup"}).replace(
                directory / "last.json"
            )

        save()
        try:
            if shutil.disk_usage(UPDATES).free < 1024**3:
                raise ValueError("Espacio disponible inferior a 1 GiB. Comprueba el volumen")
            info["backup"] = str(
                directory / ("before-" + now.strftime("%Y%m%d-%H%M%S") + ".sqlite3")
            )
            with tempfile.TemporaryDirectory(dir=UPDATES) as tmp:
                result = prepare(ledger, weekly, now.astimezone(ZONE).date(), Path(tmp), info)
            info.update(status=result, success=ledger.now(), stage="complete")
            if weekly:
                info["weekly_ok"] = ledger.now()
            for old in sorted(directory.glob("before-*.sqlite3"))[:-7]:
                try:
                    old.unlink()
                except OSError:
                    info["cleanup_pending"] = True
        except Exception as exc:
            info.update(
                status="failed",
                error=str(exc)[:240] if isinstance(exc, ValueError) else type(exc).__name__,
            )
            raise
        finally:
            info.update(ended=ledger.now(), version=ledger.latest()["version"])
            info.pop("backup", None)
            save()
            with (directory / "history.jsonl").open("a") as log:
                log.write(encode(info) + "\n")
        return info


def status(database):
    path = Path(str(Path(database).resolve()) + ".jobs") / "last.json"
    return read(path) if path.exists() else {"status": "pending"}


def next_run(info, now):
    """Once a day on the Mac. Retry after an hour if a previous attempt was interrupted."""
    if not info.get("started"):
        return True
    if (
        info.get("success")
        and datetime.fromisoformat(info["success"]).astimezone(ZONE).date()
        == now.astimezone(ZONE).date()
    ):
        return False
    return now - datetime.fromisoformat(info["started"]) >= timedelta(hours=1)


def refresh_while_open(database):
    while True:
        try:
            if next_run(status(database), datetime.now(UTC)):
                print("Actualización municipal", run(database)["status"], flush=True)
        except (
            OSError,
            ValueError,
            RuntimeError,
            sqlite3.Error,
            KeyError,
            subprocess.SubprocessError,
        ) as exc:
            print("Actualización pendiente", type(exc).__name__, flush=True)
        time.sleep(900)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--weekly", action="store_true")
    args = parser.parse_args()
    print(encode(run(args.db, args.weekly)))

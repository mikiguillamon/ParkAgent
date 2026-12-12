"""Download immutable BCN inputs. The manifest is the only hand-off to the audit."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "Data/Pre/catalogo_fuentes_aparcamiento.json"
RAW = ROOT / "Data/raw/BCN"
PIN = ROOT / "docs/auditoria/fuentes.json"
CHECK = PIN.with_name("dum.json")
HOST = "https://opendata-ajuntament.barcelona.cat/data"
API = HOST + "/api/3/action/package_show?id="
SERIES = {"B01": "TRAMS", "B02": "HORARIS", "B03": "TARIFES"}
AUX = {
    "BCN-COL": ("colors-aparcaments-superficie", "COLORES.csv"),
    "BCN-BAR": ("20170706-districtes-barris", "BarcelonaCiutat_Barris.json"),
}
FEST_ICS = "https://ajuntament.barcelona.cat/calendarifestius/files/calendarifestius_ca.ics"
TAX_INDEX = "https://ajuntament.barcelona.cat/hisenda/ca/normativa"
TAX_PDF = re.compile(
    r"https://ajuntament\.barcelona\.cat/hisenda/sites/default/files/normativa/"
    r"[0-9]{4}-[0-9]{2}/[a-zA-Z0-9._-]+\.pdf"
)
MIME = {
    "csv": "text/csv",
    "json": "application/json",
    "zip": "application/zip",
    "ics": "text/calendar",
    "html": "text/html",
    "pdf": "application/pdf",
}
MAX_BYTES = 16 * 1024 * 1024


def digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def version(manifest: Path = PIN, contrast: Path = CHECK) -> str:
    return digest(manifest.read_bytes() + b"\0" + contrast.read_bytes())


def blob(sha: str) -> Path:
    if not re.fullmatch("[0-9a-f]{64}", sha):
        raise ValueError("SHA-256 inválido")
    return RAW / "sha256" / sha


def read_checked(entry: dict) -> bytes:
    body = blob(entry["sha256"]).read_bytes()
    if digest(body) != entry["sha256"]:
        raise ValueError(f"Hash incorrecto en {entry['name']}")
    return body


def download(url: str, kind: str, redirects: int = 2, *, limit: int = MAX_BYTES) -> bytes:
    if not 0 < limit <= 48 * 1024 * 1024:
        raise ValueError("Límite de descarga no válido")
    if kind in ("ics", "html", "pdf"):
        if not (
            (kind == "ics" and url == FEST_ICS)
            or (kind == "html" and url == TAX_INDEX)
            or (kind == "pdf" and TAX_PDF.fullmatch(url))
        ):
            raise ValueError("Origen de festivos o normativa inesperado")
        redirects = 0
    elif not url.startswith((HOST + "/dataset/", API, HOST.removesuffix("/data") + "/resources/")):
        raise ValueError("Origen ajeno a Open Data BCN")
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "download"
        result = subprocess.run(
            [
                "curl",
                "-q",
                "--globoff",
                "--fail",
                "--silent",
                "--show-error",
                "--proto",
                "=https",
                "--connect-timeout",
                "10",
                "--max-time",
                "75",
                "--retry",
                "2",
                "--max-filesize",
                str(limit),
                "--output",
                str(target),
                "--write-out",
                "%{http_code} %{content_type}\\n%{redirect_url}",
                url,
            ],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
        header, _, redirect = result.stdout.partition("\n")
        if redirect and redirects:
            return download(redirect, kind, redirects - 1, limit=limit)
        media = header.split(";")[0].lower().strip()
        if media != "200 " + MIME[kind] or not 0 < target.stat().st_size <= limit:
            raise ValueError(f"Respuesta inesperada de {url}: {media}")
        return target.read_bytes()


def archive(body: bytes) -> str:
    sha = digest(body)
    dest = blob(sha)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if digest(dest.read_bytes()) != sha:
            raise ValueError(f"Original dañado en {dest}")
    else:
        with tempfile.NamedTemporaryFile(dir=dest.parent) as stream:
            stream.write(body)
            stream.flush()
            try:
                os.link(stream.name, dest)
            except FileExistsError:
                if digest(dest.read_bytes()) != sha:
                    raise ValueError(f"Original dañado en {dest}") from None
    return sha


def check_terms(meta: dict, key: str) -> None:
    if meta.get("license_id") != "CC-BY-4.0" or meta.get("token_required") == "Yes":
        raise ValueError(f"Revisar acceso y licencia para {key}")


def collect_file(key: str, slug: str, name: str) -> dict:
    data = download(API + slug, "json")
    meta = json.loads(data)["result"]
    if meta["name"] != slug or meta["state"] != "active":
        raise ValueError(f"Ficha inesperada para {key}")
    check_terms(meta, key)
    [resource] = [r for r in meta["resources"] if r["name"] == name and r["state"] == "active"]
    url = f"{HOST}/dataset/{UUID(meta['id'])}/resource/{UUID(resource['id'])}/download"
    if resource["url"] != url or resource.get("token_required") == "Yes":
        raise ValueError(f"URL inesperada en {key}")
    kind = name.split(".")[-1]
    content = download(url, kind)
    return {
        "source_url": HOST + "/dataset/" + slug,
        "dataset_id": meta["id"],
        "publisher": meta["author"],
        "license_expression": meta.get("license_id"),
        "terms_url": meta.get("license_url"),
        "metadata_sha256": archive(data),
        "distribution_id": resource["id"],
        "name": name,
        "url": url,
        "mime": MIME[kind],
        "last_modified": resource.get("last_modified"),
        "catalog_bytes": int(resource["size"]),
        "size": len(content),
        "sha256": archive(content),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "effective_at": None,
    }


def discover() -> dict:
    catalog = json.loads(CATALOG.read_bytes())
    records = {r["id"]: r for r in catalog["records"]}
    if len(records) != len(catalog["records"]):
        raise ValueError("ID de fuente duplicado")
    slugs = {key: records[key]["additional_urls"][0].split("/")[-1] for key in SERIES}
    slugs.update({key: spec[0] for key, spec in AUX.items()})
    sources, resources = {}, {}
    for key, slug in slugs.items():
        if not re.fullmatch("[a-z0-9-]+", slug):
            raise ValueError(slug)
        data = download(API + slug, "json")
        meta = json.loads(data)["result"]
        if meta["name"] != slug or meta["state"] != "active":
            raise ValueError(f"Ficha inesperada para {key}")
        check_terms(meta, key)
        sources[key] = {
            "dataset_id": meta["id"],
            "source_url": HOST + "/dataset/" + slug,
            "publisher": meta["author"],
            "license_expression": meta.get("license_id"),
            "terms_url": meta.get("license_url"),
            "catalog_modified": meta["metadata_modified"],
            "metadata_sha256": archive(data),
            "frequency": meta.get("frequency"),
        }
        resources[key] = {}
        for r in meta["resources"]:
            if r.get("state") != "active":
                continue
            if key in SERIES:
                match = re.fullmatch(
                    r"(\d{4}_[1-4]T)_" + SERIES[key] + r"\.csv\.zip", r["name"], re.IGNORECASE
                )
                if not match or match[1] < "2024_4T":
                    continue
                period = match[1]
            elif r["name"] == AUX[key][1]:
                period = "aux"
            else:
                continue
            if period in resources[key]:
                raise ValueError(f"Distribución ambigua {key} {period}")
            resources[key][period] = r
        if not resources[key]:
            raise ValueError(f"Falta {key}")

    common = set.intersection(*(set(resources[k]) for k in SERIES))
    if len(common) < 2:
        raise ValueError("Se necesitan al menos dos cortes comunes")
    files = []
    for key, group in resources.items():
        for period, r in sorted(group.items()):
            if period != "aux" and period not in common:
                continue
            dataset = UUID(sources[key]["dataset_id"])
            url = f"{HOST}/dataset/{dataset}/resource/{UUID(r['id'])}/download"
            if r["url"] != url or r.get("token_required") == "Yes":
                raise ValueError(f"URL no reconocida para {r['name']}")
            kind = r["name"].rsplit(".", 1)[1].lower()
            print(key, r["name"], file=sys.stderr, flush=True)
            data = download(url, kind)
            if r.get("size") and int(r["size"]) != len(data):
                raise ValueError(f"Tamaño inesperado en {r['name']}")
            files.append(
                {
                    "source_id": key,
                    "period": period,
                    "name": r["name"],
                    "url": url,
                    "distribution_id": r["id"],
                    "mime": MIME[kind],
                    "size": len(data),
                    "created": r["created"],
                    "last_modified": r.get("last_modified"),
                    "effective_at": None,
                    "retrieved_at": datetime.now(UTC).isoformat(),
                    "sha256": archive(data),
                }
            )
    return {
        "adapter": "bcn-1",
        "seed_sha256": digest(CATALOG.read_bytes()),
        "sources": sources,
        "unmatched_periods": {k: sorted(set(resources[k]) - common) for k in SERIES},
        "files": files,
        "status": "quarantine",
    }


def restore(manifest: dict) -> None:
    for entry in manifest["files"]:
        if blob(entry["sha256"]).exists():
            read_checked(entry)
            continue
        data = download(entry["url"], entry["name"].rsplit(".", 1)[1].lower())
        if digest(data) != entry["sha256"]:
            raise ValueError(f"La distribución ha cambiado: {entry['name']}")
        archive(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--restore", action="store_true", help="Recupera los ficheros fijados en docs"
    )
    if parser.parse_args().restore:
        restore(json.loads(PIN.read_bytes()))
        print("Distribuciones verificadas.")
        return
    manifest = discover()
    body = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
    path = RAW / "manifests" / (digest(body) + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    print(path)


if __name__ == "__main__":
    main()

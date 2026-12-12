"""Archive Barcelona's public street inventory independently of the AREA snapshots."""

import argparse
import json
import sys
from datetime import UTC, datetime
from uuid import UUID

from .fetch import API, HOST, MIME, PIN, RAW, archive, blob, digest, download, read_checked

STREET_PIN = PIN.with_name("via-publica.json")
SOURCES = {
    "B04": ("infraestructures-inventari-senyals", "Infraestructures_Inventari_Senyals.csv"),
    "BCN-TIP": ("infraestructures-tipologia-senyals", "Infraestructures_M_Senyals.csv"),
    "B05": ("infraestructures-inventari-suports", "Infraestructures_Inventari_Suports.csv"),
    "B06": (
        "infraestructures-inventari-senyalitzacio",
        "Infraestruc_Mobiliari_Urba_Senyalitzacio.csv",
    ),
    "B07": ("infraestructures-inventari-reserves", "Infraestructures_Inventari_Reserves.csv"),
    "B10": ("obres", "obres_espai_public.csv"),
}


def get_file(key: str, entry: dict) -> bytes:
    kind = entry["name"].rsplit(".", 1)[-1]
    limit = (48 if key == "B04" else 24) * 1024 * 1024
    return download(entry["url"], kind, limit=limit)


def collect(key: str) -> dict:
    slug, name = SOURCES[key]
    data = download(API + slug, "json")
    meta = json.loads(data)["result"]
    if meta["name"] != slug or meta["state"] != "active" or meta.get("token_required") == "Yes":
        raise ValueError(f"Revisar acceso público a {key}")
    if meta.get("license_id") != "CC-BY-4.0":
        raise ValueError(f"Revisar licencia de {key}")
    [resource] = [r for r in meta["resources"] if r["name"] == name and r["state"] == "active"]
    url = f"{HOST}/dataset/{UUID(meta['id'])}/resource/{UUID(resource['id'])}/download"
    if resource["url"] != url or resource.get("token_required") == "Yes":
        raise ValueError(f"Revisar URL o acceso a {key}")
    content = get_file(key, resource)
    return {
        "source_url": HOST + "/dataset/" + slug,
        "dataset_id": meta["id"],
        "publisher": meta["author"].strip(),
        "license_expression": meta["license_id"],
        "terms_url": meta.get("license_url"),
        "metadata_sha256": archive(data),
        "distribution_id": resource["id"],
        "name": name,
        "url": url,
        "mime": MIME["csv"],
        "last_modified": resource.get("last_modified"),
        "catalog_bytes": int(resource["size"]),
        "size": len(content),
        "sha256": archive(content),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "effective_at": None,
    }


def restore(manifest: dict):
    for key, entry in manifest["files"].items():
        if blob(entry["sha256"]).exists():
            read_checked(entry)
            continue
        data = get_file(key, entry)
        if digest(data) != entry["sha256"]:
            raise ValueError(
                f"{key} ha cambiado. Conservar el histórico y generar un corte separado."
            )
        archive(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true")
    if parser.parse_args().restore:
        restore(json.loads(STREET_PIN.read_bytes()))
        print("Inventarios verificados.")
        return
    files = {}
    for key in SOURCES:
        print(key, file=sys.stderr, flush=True)
        files[key] = collect(key)
    manifest = {"adapter": "bcn-street-1", "status": "observations_only", "files": files}
    data = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
    path = RAW / "manifests" / (digest(data) + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(path)


if __name__ == "__main__":
    main()

"""Portable, allowlisted Barcelona reference snapshot. No field notes, reports or live DB."""

import argparse
import json
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from services.app.streets import GRAPH
from services.ingestion.fetch import PIN, ROOT, blob, digest, version
from services.ingestion.street_sources import STREET_PIN

BUNDLE = ROOT / "deploy/bcn.zip"
INDEX = BUNDLE.with_suffix(".json")


def members():
    base = Path("derived/BCN") / version()[:12]
    via = base / "via" / ("2026-12-12-" + digest(STREET_PIN.read_bytes())[:12])
    rows = json.loads(PIN.read_bytes())["files"]
    districts = next(r for r in rows if r["source_id"] == "BCN-BAR")
    return {
        *(base / name for name in ("tramos.geojson", "discrepancias.json", "metricas.json")),
        *(
            via / name
            for name in ("resumen.json", "evidencias.json", "mapa.html", "discrepancias.html")
        ),
        *(
            blob(r["sha256"]).relative_to(ROOT / "Data")
            for r in (districts, json.loads(GRAPH.read_bytes()))
        ),
    }


def pack():
    hashes = {}
    with ZipFile(BUNDLE, "w") as archive:
        for path in sorted(members()):
            body = (ROOT / "Data" / path).read_bytes()
            hashes[str(path)] = digest(body)
            archive.writestr(ZipInfo(str(path)), body, compress_type=ZIP_DEFLATED, compresslevel=8)
    INDEX.write_text(
        json.dumps(
            {"version": version(), "sha256": digest(BUNDLE.read_bytes()), "files": hashes}, indent=2
        )
        + "\n"
    )


def restore(target=ROOT / "Data", bundle=BUNDLE, index=INDEX):
    info = json.loads(index.read_bytes())
    allowed = {str(p) for p in members()}
    if (
        info["version"] != version()
        or set(info["files"]) != allowed
        or digest(bundle.read_bytes()) != info["sha256"]
    ):
        raise ValueError("Paquete de Barcelona distinto de la referencia")
    missing = []
    with ZipFile(bundle) as archive:
        if sorted(archive.namelist()) != sorted(allowed):
            raise ValueError("Contenido del paquete inesperado")
        for entry in archive.infolist():
            if entry.file_size > 32 * 1024 * 1024:
                raise ValueError("Fichero demasiado grande")
            name = entry.filename
            dest = target / name
            expected = info["files"][name]
            if digest(archive.read(entry)) != expected:
                raise ValueError(f"Datos dañados en {name}")
            if dest.exists():
                if digest(dest.read_bytes()) != expected:
                    raise ValueError(f"Se conserva el fichero local diferente en {name}")
            else:
                missing.append(dest)
        for dest in missing:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
                tmp.write(archive.read(str(dest.relative_to(target))))
                tmp.flush()
                os.link(tmp.name, dest)
    return len(missing)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack", action="store_true", help="Recrear desde el corte de referencia ya preparado"
    )
    if parser.parse_args().pack:
        pack()
    print("Barcelona", version()[:12], "· Instalados", restore(), "ficheros")

"""Generate a local secret and pass only its digest to a staging installation."""

import hashlib
import os
import secrets

from services.ingestion.fetch import ROOT


def generate():
    os.umask(0o077)
    private = ROOT / "Data/private"
    private.mkdir(parents=True, exist_ok=True)
    file = private / "staging.txt"
    if not file.exists():
        with file.open("x") as f:
            f.write(secrets.token_urlsafe(36) + "\n")
    secret = file.read_text().strip()
    if len(secret) < 32:
        raise ValueError("Credencial incompleta")
    env = private / "staging.env"
    env.write_text("PARKAGENT_ADMIN_SHA256=" + hashlib.sha256(secret.encode()).hexdigest() + "\n")
    print("Usuario parkagent · Clave guardada en", file)
    print("docker compose --env-file Data/private/staging.env up --build -d")


if __name__ == "__main__":
    generate()

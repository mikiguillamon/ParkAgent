"""Authenticated smoke test for the private installation. No external requests or mutations."""

import base64
import gzip
import http.client
import json
import os
from pathlib import Path


def check(host, port, origin, password):
    token = base64.b64encode(("parkagent:" + password).encode()).decode()

    def request(path, status=200, *, auth=True, body=None, override=None):
        headers = {
            "Host": origin.split("://")[1],
            "Origin": origin,
            "Content-Type": "application/json",
        }
        if auth:
            headers["Authorization"] = "Basic " + token
        if override:
            headers.update(override)
        conn = http.client.HTTPConnection(host, port, timeout=12)
        try:
            conn.request(
                "GET" if body is None else "POST",
                path,
                headers=headers,
                body=json.dumps(body) if body is not None else None,
            )
            resp = conn.getresponse()
            raw = resp.read()
            if resp.status != status:
                raise RuntimeError(f"{path} · {resp.status} en vez de {status}")
            return gzip.decompress(raw) if resp.getheader("Content-Encoding") == "gzip" else raw
        finally:
            conn.close()

    request("/healthz", auth=False)
    for path in ("/", "/revision", "/api/queue", "/api/operations", "/api/city"):
        request(path, 401, auth=False)
    request("/", 403, override={"Host": "invalido.example"})
    request("/api/compare", 403, body={}, override={"Origin": "https://invalido.example"})
    request("/api/decision", 401, auth=False, body={})
    request("/")
    request("/revision")
    city = json.loads(request("/api/city"))
    ops = json.loads(request("/api/operations"))
    if ops["parking"]["prices"] or ops["parking"]["entries"]:
        raise RuntimeError("Observaciones locales inesperadas")
    ids = [city["segments"][0]["id"], city["parks"][0]["id"]]
    result = json.loads(
        request(
            "/api/compare",
            body={
                "ids": ",".join(ids),
                "version": city["version"],
                "parking_version": city["parking_version"],
                "profile": "visitor",
                "badge": "C",
                "authorized": False,
                "start": "2026-12-14T10:00",
                "end": "2026-12-14T11:00",
            },
        )
    )
    if set(result) != set(ids) or any(row["cents"] is not None for row in result.values()):
        raise RuntimeError("Comparación sin tarifas fallida")
    print(
        "OK",
        city["version"][:12],
        len(city["segments"]),
        len(city["parks"]),
        ops["updates"]["status"],
    )


if __name__ == "__main__":
    internal = Path("Data/review/staging.key")
    if internal.is_file():
        check(
            "127.0.0.1",
            8080,
            os.environ.get("PARKAGENT_ORIGIN", "http://127.0.0.1:8787"),
            internal.read_text().strip(),
        )
    else:
        check(
            "127.0.0.1",
            int(os.environ.get("CHECK_PORT", "8787")),
            "http://127.0.0.1:8787",
            Path("Data/private/staging.txt").read_text().strip(),
        )

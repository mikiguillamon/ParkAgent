"""Exercise either installation on loopback without changing application data."""

import base64
import gzip
import http.client
import json
import os
from pathlib import Path


def check(host, port, origin, password=None):
    production = password is None
    if not production:
        token = base64.b64encode(("parkagent:" + password).encode()).decode()

    def request(path, status=200, *, auth=True, body=None, override=None):
        headers = {
            "Host": origin.split("://")[1],
            "Origin": origin,
            "Content-Type": "application/json",
        }
        if auth and not production:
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
            if production and resp.getheader("Set-Cookie"):
                raise RuntimeError("Cookie inesperada en producción")
            return gzip.decompress(raw) if resp.getheader("Content-Encoding") == "gzip" else raw
        finally:
            conn.close()

    request("/healthz", auth=False)
    request("/", 403, override={"Host": "invalido.example"})
    request("/api/compare", 403, body={}, override={"Origin": "https://invalido.example"})
    if production:
        for path in (
            "/revision",
            "/operaciones",
            "/comunidad",
            "/api/queue",
            "/api/operations",
            "/version",
        ):
            request(path, 404)
        if b"data-public" not in request("/"):
            raise RuntimeError("No se encontró la interfaz pública")
        for path in ("/app.js", "/text.js", "/common.js", "/api/coverage"):
            request(path)
        state = "production"
    else:
        for path in ("/", "/revision", "/api/queue", "/api/operations", "/api/city", "/version"):
            request(path, 401, auth=False)
        request("/api/decision", 401, auth=False, body={})
        request("/")
        request("/revision")
        if b"data-public" not in request("/?vista=publica"):
            raise RuntimeError("Falta la vista de prueba")
        state = json.loads(request("/api/operations"))["updates"]["status"]
    city = json.loads(request("/api/city"))
    if city["parking_counts"]["prices"] or city["parking_counts"]["entries"]:
        raise RuntimeError("Observaciones locales inesperadas")
    ids = [city["segments"][0]["id"], city["parks"][0]["id"]]
    params = {
        "ids": ",".join(ids),
        "version": city["version"],
        "parking_version": city["parking_version"],
        "profile": "visitor",
        "badge": "C",
        "authorized": False,
        "start": "2026-12-14T10:00",
        "end": "2026-12-14T11:00",
    }
    result = json.loads(request("/api/compare", body=params))
    if set(result) != set(ids) or any(row["cents"] is not None for row in result.values()):
        raise RuntimeError("Comparación sin tarifas fallida")
    street = json.loads(request("/api/stay", body=params | {"segment": ids[0]}))
    garage = json.loads(request("/api/option", body=params | {"ids": ids[1]}))[ids[1]]
    if garage["park"]["operator"] or (production and (street["tasks"] or street["alerts"])):
        raise RuntimeError("Datos inesperados en el detalle")
    print(
        "OK",
        city["version"][:12],
        len(city["segments"]),
        len(city["parks"]),
        state,
    )


if __name__ == "__main__":
    internal = Path("Data/review/staging.key")
    if os.environ.get("PARKAGENT_MODE") == "production":
        check("127.0.0.1", 8080, os.environ["PARKAGENT_ORIGIN"])
    elif internal.is_file():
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

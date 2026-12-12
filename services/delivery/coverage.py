"""Measure both scopes on an isolated public Docker seed, without any local overlays."""

from collections import Counter
from contextlib import closing

from shapely import MultiLineString, Point

from services.app.prices import LOCAL_RATES
from services.delivery.server import application, initialize
from services.review.store import Ledger
from services.review.web import load_city


def scopes(data):
    if data["parking_counts"]["prices"] or data["parking_counts"]["entries"]:
        raise ValueError("Solo se admite el inventario abierto")
    segments = {s["id"]: s for s in data["segments"]}
    # Same first-line midpoint, map projection and distance to each line as Atlas.
    # Fixed point for both releases even if a future inventory renumbers this segment.
    origin = Point(1717.3, 69.65)
    points = {
        s["id"]: Point(
            [
                (x - o) * k
                for x, o, k in zip(s["coords"], data["origin"], data["scale"], strict=True)
            ]
        )
        for s in data["parks"]
    }
    shapes = {uid: MultiLineString(s["lines"]) for uid, s in segments.items()} | points
    local = [uid for uid, shape in shapes.items() if origin.distance(shape) <= 500]
    return local, list(shapes), segments


def measure(city, ledger):
    local, ids, segments = scopes(city.map_data)
    line = segments["19"]["lines"][0]
    assert segments["19"]["address"] == "ALI BEI, 42, C"
    assert [(a + b) / 2 for a, b in zip(line[0], line[-1], strict=True)] == [1717.3, 69.65]
    print(city.version, city.parking_version)
    for profile, car in [("visitor", "no"), ("delivery", "no"), ("delivery", "yes")]:
        for end in ("11:00", "12:00"):
            body = {
                "version": city.version,
                "parking_version": city.parking_version,
                "profile": profile,
                "deliveryCar": car,
                "authorized": profile == "delivery",
                "badge": "C",
                "start": "2026-12-14T10:00",
                "end": "2026-12-14T" + end,
            }
            quotes = {}
            for i in range(0, len(ids), 180):
                quotes.update(city.compare(ledger, body | {"ids": ",".join(ids[i : i + 180])}))
            assert quotes.keys() == set(ids)
            for scope, selection in [("500m", local), ("BCN", ids)]:
                print(scope, profile, car, end)
                counts = Counter()
                for uid in selection:
                    q = quotes[uid]
                    group = segments[uid]["zone"] if uid in segments else "P"
                    counts[group, "total" if q["cents"] is not None else q["reason"]] += 1
                print(dict(sorted(counts.items())))
                print(
                    "Referencias sin total",
                    dict(
                        Counter(
                            quotes[uid]["budget"]["kind"]
                            for uid in selection
                            if quotes[uid].get("budget")
                        )
                    ),
                )


if __name__ == "__main__":
    app = application()
    if not app.public_site or LOCAL_RATES.exists() or app.database.exists():
        raise ValueError("Usa una imagen pública con volumen nuevo")
    initialize(app.database)
    with closing(Ledger(app.database, read_only=True)) as db:
        measure(load_city(app, db), db)

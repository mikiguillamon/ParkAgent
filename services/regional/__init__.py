"""Regional parking inventories, distinct from Barcelona's planner."""

from .availability import LiveBatch
from .catalog import read_catalog
from .girona import SOURCES, warnings
from .interchange import interchange

_batch = LiveBatch()


def snapshot(*, live=False):
    girona, vigo = read_catalog()
    if live:
        return {
            "source": vigo["source"],
            "license_url": vigo["license_url"],
            "url": vigo["url"],
            **_batch.request(vigo["places"]),
        }
    return {
        "cities": [
            interchange(),
            girona
            | {
                "conditions_url": SOURCES["access"],
                "traffic_url": SOURCES["traffic"],
                "restricted": [p["id"] for p in warnings(girona["places"])],
            },
            vigo,
        ]
    }

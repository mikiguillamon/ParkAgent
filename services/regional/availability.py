"""One ephemeral batch of parking observations. No prediction of occupancy on arrival."""

import json
import subprocess
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic
from zoneinfo import ZoneInfo

from services.ingestion.fetch import digest

from .catalog import VIGO, fetch, vigo_place

ZONE = ZoneInfo("Europe/Madrid")
TTL = timedelta(minutes=6)
INTERVAL = 180


def instant(text):
    """The source provides local clock time without offset. Reject gaps and folds."""
    wall = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    local = wall.replace(tzinfo=ZONE)
    if local.utcoffset() != local.replace(fold=1).utcoffset():
        return None
    return local.astimezone(UTC)


def readings(raw, places, now):
    rows = json.loads(raw)
    if not isinstance(rows, list) or len(rows) != len(places):
        raise ValueError("Corte de Vigo incompleto o pendiente de revisión")
    expected = {p["id"]: p for p in places}
    records = {}
    for row in rows:
        item = vigo_place(row)
        uid = item["id"]
        if item != expected.pop(uid, None):
            raise ValueError("Revisar el catálogo de Vigo")
        observed = instant(row["fechahora"])
        free, total, pct = row["plazaslibres"], row["totalplazas"], row["ocupacion"]
        if not (
            observed
            and timedelta(0) <= now - observed < TTL
            and type(free) is int
            and type(total) is int
            and 0 <= free <= total
            and total > 0
            and type(pct) is int
            and 0 <= pct <= 100
            and abs(100 * (total - free) - total * pct) < total
        ):
            continue
        records[uid] = {
            "free": free,
            "total": total,
            "observed_at": observed.isoformat(),
            "expires_at": (observed + TTL).isoformat(),
        }
    return records


class LiveBatch:
    def __init__(self):
        self.lock = Lock()
        self.next_attempt = 0
        self.last = None

    def request(self, places):
        # Do not let simultaneous requests tie up the remaining WSGI workers.
        if not self.lock.acquire(blocking=False):
            return {"status": "busy", "readings": {}}
        try:
            if monotonic() >= self.next_attempt:
                self.next_attempt = monotonic() + INTERVAL
                try:
                    raw = fetch(VIGO)
                    now = datetime.now(UTC)
                    self.last = {
                        "readings": readings(raw, places, now),
                        "retrieved_at": now.isoformat(),
                        "sha256": digest(raw),
                    }
                except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
                    self.last = None
            if self.last is None:
                return {"status": "failed", "readings": {}}
            now = datetime.now(UTC)
            fresh = {
                k: v
                for k, v in self.last["readings"].items()
                if datetime.fromisoformat(v["observed_at"])
                <= now
                < datetime.fromisoformat(v["expires_at"])
            }
            return self.last | {
                "status": "ok" if fresh else "expired",
                "readings": fresh,
                "now": now.isoformat(),
            }
        finally:
            self.lock.release()

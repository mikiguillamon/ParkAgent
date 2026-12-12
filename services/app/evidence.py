"""A reviewed documentary edition is an input to estimates, never a permission."""

import hashlib
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

MATRIX = Path(__file__).with_name("normativa.json")
PIN = "733f4250f35b6758f20e5ce56a4cac1b1e60e454ff28a9b5cfbe9341f24475ec"
BCN = ZoneInfo("Europe/Madrid")


@lru_cache(maxsize=1)
def _edition(raw):
    return json.loads(raw)


def verified():
    """Keep the original document identity available for monitoring after expiry."""
    try:
        raw = MATRIX.read_bytes()
    except OSError:
        return None
    if hashlib.sha256(raw).hexdigest() != PIN:
        return None
    return _edition(raw)


def current(*, today=None):
    """Check bytes on every request, even with an already loaded City."""
    book = verified()
    if not book or (today or datetime.now(BCN).date()).isoformat() >= book["review_before"]:
        return None
    return book


def available(book, keys, day):
    if not book or day.isoformat() >= book["review_before"]:
        return False
    when = day.isoformat()
    for key in keys:
        claim = book["claims"].get(key)
        if not claim or not claim["requires"]:
            return False
        window = claim.get("window", {})
        if not window.get("from", "") <= when < window.get("before", "9999-12-31"):
            return False
        for source in claim["requires"]:
            src = book["sources"].get(source)
            if not src or src.get("status") != "active" or not src.get("license"):
                return False
            if (src.get("effective_at") or "") > when or (
                src.get("effective_before") or "9999-12-31"
            ) <= when:
                return False
    return True


def explain(book, keys):
    if not book:
        return []
    rows = []
    for key in dict.fromkeys(keys):
        claim = book["claims"].get(key)
        if not claim:
            continue
        src = book["sources"][claim["source"]]
        rows.append(
            {
                "id": key,
                "es": claim["es"],
                "ca": claim["ca"],
                "name": src["name"],
                "url": src["url"],
                "locator": claim["locator"],
                "reviewed": book["reviewed"],
                "source": claim["source"],
                "reference": src["reference"],
                "reference_kind": src["reference_kind"],
                "effective_at": src.get("effective_at"),
            }
        )
    return rows

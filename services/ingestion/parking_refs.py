"""Reviewed public budget inputs. A ceiling or an unassigned price is not a tariff."""

import json
import re
from datetime import date

from .fetch import PIN, digest

EVIDENCE = PIN.with_name("parking-references.json")
CHECKSUM = "3b65762ccc5bb8aaaf7114237cef733d912e50025412abbfca1633f151857893"


def read_evidence(path=EVIDENCE):
    raw = path.read_bytes()
    if digest(raw) != CHECKSUM:
        raise ValueError("Revisar el informe, los máximos y las etiquetas de B11")
    return json.loads(raw)


REFERENCE = read_evidence()
B11 = REFERENCE["b11"]
LIMIT = REFERENCE["limit"]
CITY = REFERENCE["city"]
OWNER_TAGS = sorted({tag for ids in B11["classifications"].values() for tag in ids})


def ceiling_group(rec, raw_sha):
    """The original extract omitted ownership tags. Its checked raw file supplies the IDs."""
    for key, ids in B11["reviewed_ids"].items():
        if rec["id"] not in ids:
            continue
        if raw_sha != B11["sha256"] and not set(B11["classifications"][key]) <= set(rec["tags"]):
            continue
        if key == "BSM" and rec["owner"] == "0010203001001001":
            return key
        if key == "SABA Catedral" and rec["name"] == key and rec["address"] == "Av Catedral 9":
            return key
    return None


def single_minute(park, day):
    """Treat the record date only as an age filter, never as the tariff's effective date."""
    if len(park.get("rates", {})) != 1 or not park.get("modified"):
        return None
    try:
        modified = date.fromisoformat(park["modified"][:10])
    except ValueError:
        return None
    if not date(CITY["reference"], 1, 1) <= modified <= day:
        return None
    key, label = next(iter(park["rates"].items()))
    match = re.fullmatch(r"(0,[0-9]{6}) euros en fraccions d'(?:1|un) minut", label)
    if match and match[1].replace(",", ".") == B11["minute_eur"].get(key):
        return key, B11["minute_eur"][key]
    return None

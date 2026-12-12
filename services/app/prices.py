"""Indicative comparisons, kept outside the decision engine and its approved-rule contract."""

import json
import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from services.ingestion.parking import CUT
from services.review.schedules import parse
from services.rules.model import instant

LOCAL_RATES = CUT / "area.json"
AREA = json.loads(LOCAL_RATES.read_bytes()) if LOCAL_RATES.exists() else {"holidays": {}}
# Exact B03 ids and codes in the reference extract. A alone doesn't tell us 1 vs 2 h.
GATES = {
    ("AZL", "46", "A"): ("A", 60),
    ("AZL", "47", "B"): ("B", 120),
    ("VM", "53", "MA1"): ("A", 60),
    ("VM", "54", "MA2"): ("A", 120),
    ("VM", "56", "MB2"): ("B", 120),
}


def holiday(day):
    dates = AREA["holidays"].get(str(day.year))
    return day.strftime("%m-%d") in dates if dates else None


def minutes(start, end):
    return int((instant(end) - instant(start)).total_seconds() // 60)


def cents(amount):
    return int((amount * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Rate:
    euro: Decimal
    fraction: int = 1
    minimum: int = 0


def meter(start, end, tariffs, day_cap=None):
    """Bill contiguous tariff periods once, split at local midnight only for daily caps.

    tariffs are (aware start, aware end, Rate), sorted and nonoverlapping.
    A missing minute makes the entire quote unknown. Cap in euros per civil day.
    """
    cursor, stop = instant(start), instant(end)
    if stop <= cursor or stop - cursor > timedelta(days=7):
        raise ValueError("duration")
    parts = []
    total = Decimal(0)
    used = {}
    previous = None
    for a, b, rate in tariffs:
        a, b = instant(a), instant(b)
        if (
            b <= a
            or (previous and previous > a)
            or rate.euro < 0
            or rate.fraction <= 0
            or rate.minimum < 0
            or (day_cap is not None and day_cap < 0)
        ):
            raise ValueError("tariff")
        previous = b
        if b <= cursor or a >= stop:
            continue
        if a > cursor:
            return None
        while cursor < min(b, stop):
            local = cursor.astimezone(start.tzinfo)
            day = local.date()
            until = min(b, stop)
            if day_cap is not None:
                midnight = datetime.combine(day + timedelta(days=1), time(), start.tzinfo)
                until = min(until, instant(midnight))
            elapsed = minutes(cursor, until)
            units = (max(elapsed, rate.minimum) + rate.fraction - 1) // rate.fraction
            cost = units * rate.euro
            if day_cap is not None:
                consumed = used.get(day, Decimal(0))
                cost = min(cost, day_cap - consumed)
                used[day] = consumed + cost
            total += cost
            parts.append(
                {"start": local.isoformat(), "minutes": elapsed, "units": units, "euros": str(cost)}
            )
            cursor = until
    if cursor != stop:
        return None
    return {"cents": cents(total), "parts": parts}


def street_price(props, profile, start, end, blocked=False):
    """Only estimate a single, fully covered non-resident window. Never infer free gaps."""
    zone = props["TIPUS_TRAM"]
    result = {"cents": None, "reason": "reserved", "minutes": minutes(start, end)}
    if zone not in ("AZL", "VM"):
        return result
    key = (zone, props["ID_TARIFA"], props["tarifa"])
    if zone not in AREA or key not in GATES or props["tarifa1"] not in (None, "RES"):
        return result | {"reason": "noRate"}
    letter, limit = GATES[key]
    rate = AREA[zone][letter][profile.badge]
    result.update(
        limit=limit,
        letter=letter,
        hour_cents=rate,
        url=AREA[zone]["url"],
        observed=AREA["observed"],
    )
    if blocked or props["incidencias"]:
        return result | {"reason": "dispute"}
    if profile.vehicle != "car":
        return result | {"reason": "vehicleRate"}
    text = props["horario"] or ""
    suffix = " - inclòs festius"
    if holiday(start.date()) is None or (holiday(start.date()) and not text.endswith(suffix)):
        return result | {"reason": "calendar"}
    try:
        windows = parse(text.removesuffix(suffix))[start.weekday()]
    except ValueError:
        return result | {"reason": "unreadable"}
    if start.date() != end.date() or not any(
        a <= start.strftime("%H:%M") and end.strftime("%H:%M") <= b
        for a, b in (span.split("–") for span in windows)
    ):
        return result | {"reason": "partial"}
    if result["minutes"] > limit:
        return result | {"reason": "overLimit"}
    return result | {
        "cents": cents(Decimal(rate) * result["minutes"] / 6000),
        "reason": "proportional",
    }


@lru_cache(maxsize=512)
def schedule(text):
    """Only match complete, unambiguous B11 templates, not fragments of complex hours."""
    text = text.lower().removeprefix("dies hores ")
    if text in (
        "cada dia permanent",
        "cada dia obert 24 hores",
        "període dies hores tot l'any dies no dprefinits permanent",
        "període dies hores tot l'any dies no dprefinits de 0 a 24 h",
    ):
        return 7, "00:00", "24:00", True
    match = re.fullmatch(
        r"(tots els dies|de dilluns a (divendres|dissabtes?|diumenges?))( i vigília i festius| i festius| excepte festius)? de (\d\d:\d\d) h a (\d\d:\d\d) h",
        text,
    )
    if not match:
        return None
    _, last, special, a, b = match.groups()
    if a >= b or a >= "24:00" or b > "24:00" or a[3:] >= "60" or b[3:] >= "60":
        return None
    count = 5 if last == "divendres" else 6 if (last or "").startswith("dissabte") else 7
    return (
        count,
        a,
        b,
        False if special == " excepte festius" else True if special or not last else None,
    )


def access(hours, when):
    if not hours:
        return None
    count, a, b, holidays = hours
    if holidays is not True:
        festive = holiday(when.date())
        if festive is None or (festive and holidays is None):
            return None
        if festive:
            return False
    return when.weekday() < count and a <= when.strftime("%H:%M") < b


def garage_price(park, profile, start, end, height=None, blocked=False):
    hours = schedule(park["hours"]) if not park["alert"] else None
    entry, exit_ = access(hours, start), access(hours, end)
    duration = minutes(start, end)
    result = {"minutes": duration, "entry": entry, "exit": exit_, "cents": None, "group": "check"}
    if park["height"] and height and height > park["height"]:
        return result | {"reason": "heightLimit", "group": "excluded"}
    if entry is False or exit_ is False:
        return result | {
            "reason": "entryClosed" if entry is False else "exitClosed",
            "group": "excluded",
        }
    if blocked:
        return result | {"reason": "reported"}
    if profile.vehicle != "car":
        return result | {"reason": "vehicleRate"}
    if not park["rotation"]:
        return result | {"reason": "checkRotation"}
    if not entry or not exit_:
        return result | {"reason": "unreadable"}
    continuous = hours == (7, "00:00", "24:00", True)
    if not continuous and start.date() != end.date():
        return result | {"reason": "overnight"}
    op = park["operator"]
    if not op or not op["minute_eur"]:
        return result | {"reason": "noRate"}
    result.update(
        minute_eur=op["minute_eur"],
        hour_cents=op["hour_cents"],
        observed=op["observed"],
        url=op["url"],
    )
    result["review"] = bool(park["conflicts"])
    if duration == 60:
        return result | {"cents": op["hour_cents"], "reason": "publishedHour"}
    rate = Rate(Decimal(op["minute_eur"]))
    # Explicit model, never a reservation, discount, guaranteed bill or admission.
    quote = meter(start, end, [(start, end, rate)])
    return result | quote | {"reason": "perMinute"}


def manual_price(body, start, end):
    """Private, one-off arithmetic. Never promote user inputs to the catalog or review."""
    if set(body) != {"start", "end", "amount", "fraction", "minimum", "cap"}:
        raise ValueError("invalidPrice")

    def money(value):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,4}([.,][0-9]{1,6})?", value):
            raise ValueError("invalidPrice")
        number = Decimal(value.replace(",", "."))
        if number <= 0:
            raise ValueError("invalidPrice")
        return number

    def duration(value, minimum):
        if (
            not isinstance(value, str)
            or not re.fullmatch("[0-9]{1,4}", value)
            or not minimum <= int(value) <= 1440
        ):
            raise ValueError("invalidPrice")
        return int(value)

    rate = Rate(money(body["amount"]), duration(body["fraction"], 1), duration(body["minimum"], 0))
    cap = money(body["cap"]) if body["cap"] != "" else None
    return meter(start, end, [(start, end, rate)], day_cap=cap)

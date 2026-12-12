"""Indicative comparisons, kept outside the decision engine and its approved-rule contract."""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from services.ingestion.area import GATES, PUBLIC, SOURCES, WINDOWS, season_mismatch
from services.ingestion.parking import CUT
from services.ingestion.parking_refs import CITY, LIMIT, single_minute
from services.review.schedules import parse
from services.rules.model import instant

from .garage_hours import GarageWeek, parse_week

LOCAL_RATES = CUT / "area.json"
# The legacy Mac table is intentionally not an input, even on the workstation.
AREA = PUBLIC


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


def ordinary_mapping(props):
    """Keep both rate ids and both schedules paired, also for zero-fee hypotheses."""
    zone = props["TIPUS_TRAM"]
    key = (zone, props["ID_TARIFA"], props["tarifa"])
    secondary = ("52", "RES") if zone == "VM" else ("", None)
    if key not in GATES or (props.get("ID_TARIFA1"), props["tarifa1"]) != secondary:
        return "noRate"
    text = props.get("horario") or ""
    hours = props.get("ID_HORARIO")
    if (
        WINDOWS.get(hours) != text
        or hours != props.get("ID_HORARIO1")
        or props.get("horario1") != text
        or (hours in {"12", "13"}) != (zone == "VM")
    ):
        return "unreadable"
    return None


def street_price(props, profile, start, end, blocked=False):
    """Only estimate a single, fully covered non-resident window. Never infer free gaps."""
    zone = props["TIPUS_TRAM"]
    result = {"cents": None, "reason": "reserved", "minutes": minutes(start, end)}
    if zone not in ("AZL", "VM"):
        return result
    if blocked or props["incidencias"]:
        return result | {"reason": "dispute"}
    if profile.vehicle != "car":
        return result | {"reason": "vehicleRate"}
    if season_mismatch(props, start.date()):
        return result | {"reason": "season"}
    key = (zone, props["ID_TARIFA"], props["tarifa"])
    if invalid := ordinary_mapping(props):
        return result | {"reason": invalid}
    letter, limit = GATES[key]
    result.update(limit=limit, letter=letter, tariff_id=key[1], code=key[2])
    if start.date().isoformat() < SOURCES["OF312"]["effective_at"]:
        return result | {"reason": "beforeRate"}
    festive = holiday(start.date())
    if festive is None:
        return result | {"reason": "calendar"}
    text = props["horario"] or ""
    hours = props.get("ID_HORARIO")
    if start.date() != end.date():
        return result | {"reason": "partial"}
    if festive and hours != "85":
        return result | {"reason": "holiday"}
    windows = parse(text.removesuffix(" - inclòs festius"))[start.weekday()]
    if not any(
        a <= start.strftime("%H:%M") and end.strftime("%H:%M") <= b
        for a, b in (span.split("–") for span in windows)
    ):
        return result | {"reason": "partial", "windows": windows}
    if result["minutes"] > limit:
        return result | {"reason": "overLimit"}
    if result["minutes"] <= 2:
        return result | {"reason": "shortStay"}
    # OF 3.12 annex A or E. One ordinary stay, no pollution episode or special plan.
    if profile.badge == "0":
        rate = AREA["zero_cents"][zone][letter]
        result.update(special_zero=True)
    else:
        base = AREA["base_cents"][zone][letter]
        extra = AREA["extra_cents"][profile.badge]
        rate = base + extra
        result.update(base_cents=base, extra_cents=extra)
    # Annex G: floor to the lower multiple of five cents once, without float rounding.
    amount = rate * result["minutes"] // (60 * 5) * 5
    return result | {
        "cents": amount if amount else None,
        "hour_cents": rate,
        "reason": "ordinary" if amount else "shortStay",
        "source": "OF312" if AREA is PUBLIC else "synthetic",
        "url": SOURCES["OF312"]["url"] if AREA is PUBLIC else None,
        "observed": AREA["reviewed"],
        "published": SOURCES["OF312"]["reference"],
        "calendar_url": SOURCES["FEST"]["url"],
        "festive": festive,
    }


@lru_cache(maxsize=512)
def schedule(text):
    """Only match complete, unambiguous B11 templates, not fragments of complex hours."""
    text = text.lower().removeprefix("dies hores ")
    if text in (
        "cada dia permanent",
        "cada dia obert 24 hores",
        "dies no dprefinits permanent",
        "tot l' any permanent",
        "de dilluns a diumenges i festius obert 24 hores",
        "període dies hores tot l'any dies no dprefinits permanent",
        "període dies hores tot l'any dies no dprefinits de 0 a 24 h",
        "període dies hores tot l'any dies no dprefinits de 00:00 h a 24:00 h",
    ):
        return 7, "00:00", "24:00", True
    match = re.fullmatch(
        r"(tots els dies|de dilluns a (divendres|dissabtes?|diumenges?))( i vigília i festius| i festius| excepte festius)? de (\d\d:\d\d) h a (\d\d:\d\d) h",
        text,
    )
    if not match:
        return parse_week(text)
    _, last, special, a, b = match.groups()
    if a == b or a >= "24:00" or b > "24:00" or a[3:] >= "60" or b[3:] >= "60":
        return None
    count = 5 if last == "divendres" else 6 if (last or "").startswith("dissabte") else 7
    if a > b or (count < 7 and special and special.startswith(" i ")):
        return parse_week(text)
    return (
        count,
        a,
        b,
        False if special == " excepte festius" else True if special or not last else None,
    )


def access(hours, when, calendar=holiday):
    if not hours:
        return None
    if isinstance(hours, GarageWeek):
        return hours.covers(when, when, calendar)
    count, a, b, holidays = hours
    if holidays is not True:
        festive = calendar(when.date())
        if festive is None or (festive and holidays is None):
            return None
        if festive:
            return False
    return when.weekday() < count and a <= when.strftime("%H:%M") < b


def garage_price(park, profile, start, end, height=None, blocked=False, *, calendar_conflicts=()):
    def calendar(day):
        return None if day.isoformat() in calendar_conflicts else holiday(day)

    hours = schedule(park["hours"]) if not park["alert"] else None
    entry, exit_ = access(hours, start, calendar), access(hours, end, calendar)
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
    if isinstance(hours, GarageWeek) and not hours.covers(start, end, calendar):
        return result | {"reason": "unreadable"}
    op = park["operator"]
    if not op or not op["minute_eur"]:
        return result | {"reason": "unassignedRate" if park.get("rates") else "noRate"}
    result.update(
        source="operator",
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


def garage_budget(park, quote, start, end):
    """Alternative spending scenarios, never used for comparison, permission or a bill."""
    duration = quote["minutes"]
    if (
        quote["cents"] is not None
        or quote["reason"] not in {"checkRotation", "noRate", "unassignedRate"}
        or park["alert"]
        or park["conflicts"]
        or park["operator"]
        or not 1 <= duration <= 240
        or start.date() != end.date()
        or start.year not in (2026, 2027)
    ):
        return None
    day = start.date()
    if park["rotation"] and quote["entry"] and quote["exit"]:
        group = park["ceiling_group"]
        if group and LIMIT["effective_at"] <= day.isoformat() < LIMIT["review_before"]:
            rate = LIMIT["minute_eur_vat"][group]
            return {
                "kind": "ceiling",
                "group": group,
                "minute_eur": rate,
                "amount": cents(Decimal(rate) * duration),
            }
        single = single_minute(park, day)
        if single:
            tag, rate = single
            return {
                "kind": "record",
                "tag": tag,
                "year": park["modified"][:4],
                "minute_eur": rate,
                "amount": cents(Decimal(rate) * duration),
            }
    # One shared city benchmark. Outward rounding keeps the displayed interval inclusive.
    low, high = CITY["hour_cents"]
    return {"kind": "city", "low": low * duration // 60, "high": (high * duration + 59) // 60}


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

"""One interpretation of a stay for map, comparison and detail.

An observation can rule a candidate out of the shortlist. Only the reviewed
engine can grant permission. Fiscal hypotheses never populate the total.
"""

from datetime import datetime, time, timedelta

from services.ingestion.area import BEACH, PUBLIC, SOURCES, season_mismatch, vh_candidate
from services.rules.model import instant

from . import evidence, off_hours, prices
from .timing import timing, vh_conflict
from .windows import RESIDENT_ALL, RESIDENT_DAY, observed_windows

FAMILY = {
    "AZL": ("azl_in", "azl_out"),
    "VM": ("vm_in", "vm_out"),
    "VR": ("exclusive", "exclusive_out"),
    "DUM": ("dum_in", "dum_out"),
    "BUS": ("bus", "reserve"),
}
DEPENDENCIES = {
    "AZL": ("price", "rounding", "outside_fee", "ticket"),
    "VM": ("price", "rounding", "outside_fee", "ticket", "resident_fee"),
    "VR": ("resident", "resident_fee"),
    "DUM": ("dum_vehicle", "dum_limit", "dum_fee"),
    "BUS": (),
}
UNKNOWN = {
    "free_verified": False,
    "access": "unknown",
    "occupancy": "unknown",
    "known_cents": None,
    "fee_cents": None,
    "fee_kind": None,
    "use": "unknown",
}


def garage(entry):
    entry.update(
        UNKNOWN,
        condition="garage",
        first_action=None,
        cost_state="ordinary" if entry["cents"] is not None else "unknown",
    )


def _local(value, tz):
    return datetime.fromisoformat(value).astimezone(tz)


def _future(props, start, end, quote, profile, book):
    """Bounded search from exact civil boundaries, keeping elapsed duration."""
    schedule = quote["timing"]
    horizon = alternative = None
    if not book or schedule["state"] == "unknown":
        return horizon, alternative
    tz = start.tzinfo
    expiry = datetime.fromisoformat(book["review_before"]).replace(tzinfo=tz)
    stop = min(expiry, (instant(start) + timedelta(days=7)).astimezone(tz))
    for day in book.get("calendar_conflicts", ()):
        boundary = datetime.fromisoformat(day).replace(tzinfo=tz)
        if start < boundary < stop:
            stop = boundary
    text = props["horario"]
    windows = observed_windows(text, start, stop)
    if windows is None:
        return horizon, alternative
    if (
        windows
        and schedule["state"] == "inside"
        and quote["condition"] in ("ticket", "validate")
        and not quote["deadline"]
    ):
        # A short request need not reach either boundary. Show the sooner one
        # without extending the stay, its calculated cost or a parking reminder.
        loading = quote["condition"] == "validate"
        cap = (60 if profile.badge == "0" else 30) if loading else quote.get("limit")
        if cap:
            maximum = (instant(start) + timedelta(minutes=cap)).astimezone(tz)
            close = datetime.fromisoformat(windows[0][1]).replace(tzinfo=tz)
            target = min(maximum, close, stop)
            kind = "dumLimit" if loading else "estimateLimit"
            if target == close:
                kind = "end"
            if target == stop or (target == close and vh_candidate(props)):
                kind = "checked"
            if target >= end:
                horizon = {"until": target.isoformat(), "kind": kind}
    if schedule["state"] == "outside":
        target = datetime.fromisoformat(windows[0][0]).replace(tzinfo=tz) if windows else stop
        bound = datetime.combine(end.date(), time(), tz)
        # No promise beyond unverified holidays, the VH exception or the edition.
        while bound <= target:
            if prices.holiday(bound.date()) is not False and not text.endswith(" - inclòs festius"):
                target, windows = max(end, bound), []
                break
            if (
                props["ID_HORARIO"] == "76"
                and bound.weekday() > 4
                and target.date() == bound.date()
            ):
                windows = []
                break
            bound += timedelta(days=1)
        if vh_conflict(props, end, target):
            target, windows = end, []
        horizon = {"until": target.isoformat(), "kind": "start" if windows else "checked"}
    if (
        quote["reason"] != "partial"
        or quote["minutes"] > quote.get("limit", 0)
        or quote["minutes"] < 3
        or profile.resident_sector == "local"
        and props["TIPUS_TRAM"] == "VM"
    ):
        return horizon, alternative
    for a, _ in windows:
        arrival = datetime.fromisoformat(a).replace(tzinfo=tz)
        departure = (instant(arrival) + timedelta(minutes=quote["minutes"])).astimezone(tz)
        if arrival <= start or departure > stop or vh_conflict(props, arrival, departure):
            continue
        next_quote = prices.street_price(props, profile, arrival, departure)
        if next_quote["cents"] is not None:
            alternative = {
                "start": arrival.isoformat(),
                "end": departure.isoformat(),
                "cents": next_quote["cents"],
                "kind": "ordinary" if prices.AREA is PUBLIC else "simulation",
            }
            break
    return horizon, alternative


def _reason(props, part, profile, quote, valid, vh):
    """Return condition, expected action, exclude from shortlist, evidence."""
    zone = props["TIPUS_TRAM"]
    state = part["state"]
    inside, outside = FAMILY.get(zone, ("reserve", "reserve"))
    if zone == "VR" and props["ID_HORARIO"] == "95":
        inside = "exclusive_allday"
    if not valid:
        return "withdrawn", "check", False, []
    if state == "unknown":
        if (props.get("horario") or "").startswith("FUTBOL:"):
            return "checkSign", "check", False, ["football"]
        if vh:
            return "vh", "check", False, ["vh"]
        if season_mismatch(props, datetime.fromisoformat(part["start"]).date()):
            return "season", "check", False, ["season"]
        festive = prices.holiday(datetime.fromisoformat(part["start"]).date())
        if festive is not False:
            return "calendar" if festive is None else "holiday", "check", False, ["holiday"]
        if zone == "VR" and "DUM" in (props["horario"] or ""):
            return "exclusive", "check", False, ["exclusive_dum", "dum_in"]
        return (
            "conflict" if props["incidencias"] or quote["reason"] == "dispute" else "checkSign",
            "check",
            False,
            [inside, outside],
        )
    if state == "outside":
        if props["soloEnHorario"] == "1":
            return "onlyInside", "check", True, [outside, "general"]
        refs = [outside]
        if zone == "BUS":
            refs.append("bus")
        if zone in ("AZL", "VM"):
            refs.extend(("outside_fee", "vm_schedule" if zone == "VM" else "azl_schedule"))
        return "outside", None, False, refs
    if state == "limit":
        return "limit", "check", False, ["maximum", "sessions"]
    if zone == "DUM":
        refs = ["dum_in", "dum_vehicle", "dum_service"]
        if profile.vehicle != "goods":
            return "loadingVehicle" if profile.loading else "loadingOnly", "check", True, refs
        if not profile.loading:
            return "loadingActivity", "check", True, refs
        if not profile.authorized:
            return "loadingPermit", "permit", True, refs
        refs.extend(("dum_limit", "dum_fee"))
        if part["minutes"] > (60 if profile.badge == "0" else 30):
            return "loadingLimit", "validate", True, refs + ["dum_guild", "dum_special"]
        return "validate", "validate", False, refs
    if zone == "BUS":
        return "bus", "check", True, ["bus"]
    if zone in ("VM", "VR") and profile.resident_sector == "local":
        refs = [inside, "resident", "resident_fee", "resident_prepaid", "resident_overlap"]
        if part["minutes"] <= 2:
            refs.append("short_fee")
        return (
            "resident",
            "permit",
            False,
            refs,
        )
    if zone == "VR":
        return "exclusive", "permit", True, [inside]
    if zone not in ("AZL", "VM"):
        return "checkSign", "check", False, ["reserve"]
    refs = [inside, "ticket", "price", "rounding", "maximum", "sessions", "episode"]
    if part["minutes"] <= 2:
        refs.insert(1, "short_fee")
    if profile.resident_sector == "other" and zone == "VM":
        refs.append("resident_out")
    if profile.badge == "0":
        refs.append("zero_badge")
    return "ticket", "ticket", False, refs


def _fee(props, profile, part, start, stop):
    """Tax-only scenarios with an explicit basis. No incurred or payable total."""
    if prices.AREA is not PUBLIC or start.date().isoformat() < SOURCES["OF312"]["effective_at"]:
        return None
    reason, zone = part["reason"], props["TIPUS_TRAM"]
    secondary = (props.get("ID_TARIFA1"), props.get("tarifa1"))
    if zone in ("VM", "AZL") and prices.ordinary_mapping(props):
        return None
    if (
        reason == "validate"
        and (props["ID_TARIFA"], props["tarifa"]) == ("58", "CYD")
        and secondary == ("", None)
    ):
        return 0
    if (
        reason == "outside"
        and zone in ("AZL", "VM")
        and profile.vehicle == "car"
        and props["soloEnHorario"] == "0"
        and not vh_candidate(props)
    ):
        return 0
    if (
        reason == "resident"
        and part["minutes"] > 2
        and profile.vehicle == "car"
        and (
            zone == "VM"
            or (
                zone == "VR"
                and (props["ID_TARIFA"], props["tarifa"]) == ("52", "RES")
                and secondary == ("", None)
                and (props["ID_HORARIO"], props["horario"])
                in (("95", RESIDENT_ALL), ("76", RESIDENT_DAY))
            )
        )
        and (
            start.date() == stop.date()
            and start.weekday() < 5
            and prices.holiday(start.date()) is False
            and time(8) <= start.time() < stop.time() <= time(20)
        )
    ):
        return 20
    return None


RESERVATION_REFS = {
    "PMR": ("pmr", "pmr_plate", "pmr_dum", "pmr_fee"),
    "Taxis": ("taxi",),
    "Motos calçada": ("moto",),
    "Càrrega i descàrrega DUM": ("dum_in", "dum_out"),
    "Hotel": ("hotel",),
    "Salut": ("service",),
    "Correus": ("service",),
}


def assess(
    props,
    schedules,
    profile,
    start,
    end,
    *,
    blocked,
    book,
    detail,
    reservation=(),
    area_context=None,
):
    zone = props["TIPUS_TRAM"]
    vh = vh_conflict(props, start, end)
    resident = profile.resident_sector == "local" and zone in ("VM", "VR")
    last = (instant(end) - timedelta(minutes=1)).astimezone(start.tzinfo).date()
    keys = FAMILY.get(zone, ()) + DEPENDENCIES.get(zone, ()) + ("holiday",)
    if profile.badge == "0" and zone in ("VM", "AZL"):
        keys += ("zero_badge",)
    if zone == "DUM":
        keys += ("dum_sessions",)
    street = (props.get("ADREÇA") or "").split(",")[0]
    autumn = start.date().isoformat() >= SOURCES["BCN41187"]["effective_at"]
    if autumn and zone in ("VM", "AZL") and street in BEACH:
        keys += ("season",)
    if autumn and zone == "AZL" and street == "LITORAL" and props["ID_HORARIO"] == "85":
        keys += ("litoral",)
    valid = (
        evidence.available(book, keys, start.date())
        and evidence.available(book, keys, last)
        and start.date().isoformat() >= SOURCES["OF312"]["effective_at"]
    )
    quote = prices.street_price(props, profile, start, end, blocked or not valid)
    if resident:
        quote = {"cents": None, "minutes": quote["minutes"], "reason": "reserved"}
    if reservation:
        quote.update(cents=None, reason="dispute")
    if vh:
        quote.update(cents=None, reason="dispute")
    schedule = timing(props, schedules, quote, start, end, blocked=blocked, vh=vh, detail=True)
    if not valid:
        quote.update(cents=None, reason="dispute")
        schedule.update(free_hint=False)
        schedule.pop("free_source", None)
    quote.update(
        UNKNOWN,
        timing=schedule,
        group="check",
        cost_state=("ordinary" if prices.AREA is PUBLIC else "simulation")
        if quote["cents"] is not None
        else "unknown",
    )
    parts = schedule["parts"]
    paid_runs = 0
    billed_minutes = 0
    gap = False
    validations = 0
    quote["deadline"] = None
    refs = []
    for part in parts:
        a, b = (_local(part[k], start.tzinfo) for k in ("start", "end"))
        condition, action, excluded, ids = _reason(props, part, profile, quote, valid, vh)
        if condition == "season" and evidence.available(book, ["beach"], a.date()):
            ids.append("beach")
        if valid and "season" in keys and "season" not in ids:
            ids.append("season")
        if valid and zone == "AZL" and props["ID_HORARIO"] == "85" and street == "LITORAL":
            for season in ("litoral", "beach"):
                if evidence.available(book, [season], a.date()) and evidence.available(
                    book,
                    [season],
                    (instant(b) - timedelta(minutes=1)).astimezone(start.tzinfo).date(),
                ):
                    ids.append(season)
        if valid and reservation:
            condition, action, ids = "conflict", "check", ["reserveB07", "reserve"]
            for record in reservation:
                ids.extend(RESERVATION_REFS.get(record["category"], ()))
        if part is not parts[0] and condition == "outside" and zone in ("DUM", "VR", "BUS"):
            action = "check"
        if (
            part is not parts[0]
            and excluded
            and condition
            in (
                "exclusive",
                "loadingOnly",
                "loadingVehicle",
                "loadingActivity",
                "loadingPermit",
                "bus",
            )
        ):
            action = "move"
        if condition in ("validate", "loadingLimit"):
            validations += 1
            if validations > 1:
                condition, action, excluded = "loadingLimit", "check", True
            ids.append("dum_sessions")
        if condition == "ticket":
            billed_minutes += part["minutes"]
        if not quote["deadline"] and condition in ("validate", "loadingLimit", "ticket"):
            limit = (
                quote.get("limit")
                if condition == "ticket"
                else (60 if profile.badge == "0" else 30)
            )
            consumed = billed_minutes if condition == "ticket" else part["minutes"]
            if limit and consumed >= limit:
                at = (instant(b) - timedelta(minutes=consumed - limit)).astimezone(start.tzinfo)
                quote["deadline"] = {
                    "at": at.isoformat(),
                    "kind": "check" if condition == "ticket" else "move",
                    "conditional": True,
                }
        refs.extend(ids)
        if excluded and quote["group"] != "excluded":
            quote["group"] = "excluded"
            quote["condition"] = condition
        step = {"at": part["start"], "kind": action, "conditional": True} if action else None
        use = (
            "conditional"
            if not excluded and condition in ("ticket", "resident", "validate")
            else "unknown"
        )
        part.update(reason=condition, action=step, evidence=ids, use=use, cents=None)
        gap = gap or part["state"] == "unknown"
        part["fee_cents"] = None if gap else _fee(props, profile, part, a, b)
        if condition == "ticket":
            paid_runs += 1
            single = quote if len(parts) == 1 else prices.street_price(props, profile, a, b)
            if paid_runs == 1 and not gap:
                part["cents"] = single["cents"]
                if len(parts) > 1 and single["cents"] is not None:
                    quote.update(cost_state="partial", known_cents=single["cents"])
            elif single["cents"] is not None:
                # The later window can be priced in isolation only. No proof of a restart.
                part["reference_cents"] = single["cents"]
    if len(parts) == 1 and parts[0]["use"] == "conditional":
        quote["use"] = "conditional"
    if (
        all(p["fee_cents"] is not None or p["cents"] is not None for p in parts)
        and quote["cents"] is None
    ):
        inside = [p for p in parts if p["state"] != "outside"]
        if not inside:
            quote.update(fee_cents=0, fee_kind="outside")
        elif len(inside) == 1 and (len(parts) == 1 or inside[0]["reason"] == "ticket"):
            item = inside[0]
            quote.update(
                fee_cents=item["fee_cents"] if item["cents"] is None else item["cents"],
                fee_kind={"validate": "dum", "resident": "resident", "ticket": "mixed"}[
                    item["reason"]
                ],
            )
    primary = next((p for p in parts if p["action"]), parts[0])
    quote["first_action"] = primary["action"]
    quote.setdefault("condition", primary["reason"])
    if detail:
        quote["edition"] = book["version"] if book else None
        quote["horizon"], quote["next_window"] = _future(
            props, start, end, quote, profile, book if valid and not reservation else None
        )
        if quote["next_window"]:
            refs.extend(("ticket", "price", "rounding", "maximum", "episode"))
            if profile.badge == "0":
                refs.append("zero_badge")
        quote["evidence"] = evidence.explain(book, refs)
        quote["observations"] = {
            "B01": props["ID_TRAM"],
            "B02": props["ID_HORARIO"],
            "B03": props["ID_TARIFA"],
            "only_inside": props["soloEnHorario"],
        }
    if valid and not blocked and area_context and not resident:
        env, sources, panels, recent = area_context
        off_hours.annotate(
            quote, props, env, sources, book, keys, detail=detail, panels=panels, recent=recent
        )
        if quote.get("area_check"):
            # An older UI must not promote the previous green hint either.
            schedule["free_hint"] = False
            schedule.pop("free_source", None)
            if detail:
                quote["horizon"] = quote["next_window"] = None
    if not detail:
        for key in ("parts", "free_source", "vh_source"):
            schedule.pop(key, None)
    return quote


def lot_caution(lot):
    return bool(
        lot["near_reservations"]
        or lot["near_area"]
        or lot["near_area"] is None
        or lot["works"] is None
        or lot["hours"]
    )


def lot_entry(lot, start, end, book, detail):
    """B07 labels are not metered segments or affirmative free-use rules."""
    entry = UNKNOWN | {
        "group": "check",
        "cents": None,
        "cost_state": "unknown",
        "minutes": prices.minutes(start, end),
        "condition": "checkSign",
        "first_action": None,
        "reason": "dispute" if lot_caution(lot) or lot["works"] else "checkSign",
    }
    if detail:
        entry.update(
            lot={k: v for k, v in lot.items() if k != "lines"},
            evidence=evidence.explain(
                book, ["uncovered", "reserve", "temporal" if lot["works"] else "general"]
            ),
        )
    return entry


def access_notice(profile, start, end, book):
    """Check both driving instants, independently of the stay and occupancy."""
    if profile.badge not in ("none", "B"):
        return None
    key = "zbe" if profile.badge == "none" else "zbe_b"
    covered = [t for t in (start, end) if evidence.available(book, [key], t.date())]
    if not covered:
        return None
    affected = [
        t.isoformat()
        for t in covered
        if t.weekday() < 5
        and time(7) <= t.time() <= time(20)
        and (
            prices.holiday(t.date()) is not True
            or t.date().isoformat() in book.get("calendar_conflicts", ())
        )
    ]
    if not affected and profile.badge == "none":
        return None
    return evidence.explain(book, [key])[0] | {"check_at": affected, "route_confirmed": False}

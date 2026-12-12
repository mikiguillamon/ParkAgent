"""Describe observed street hours without changing a price or a permission decision."""

from datetime import datetime, time, timedelta

from services.ingestion.area import PUBLIC, SOURCES, VH, WINDOWS, season_mismatch, vh_candidate
from services.rules.model import instant

from . import prices
from .windows import FULL_DAY, RESIDENT_ALL, RESIDENT_DAY

BUS = {
    "72": "de Dl a Dg de 08:00 a 20:00 - inclòs festius",
    "97": "de Dl a Dg de 08:00 a 15:00 - inclòs festius",
}


def _days(start, end):
    day = start.date()
    while day < end.date() or (day == end.date() and end.time() != time.min):
        yield day
        day += timedelta(days=1)


def vh_conflict(props, start, end):
    """Only withhold the overlapping evening. Never apply the announcement as a rule."""
    return vh_candidate(props) and any(
        day.isoformat() >= VH["effective_at"]
        and day.weekday() < 5
        and start < datetime.combine(day, time(22), start.tzinfo)
        and end > datetime.combine(day, time(20), start.tzinfo)
        for day in _days(start, end)
    )


def _green_hint(props, quote, start, end):
    # The general explanation of AREA Verde explicitly mentions free parking outside
    # regulation. Even here we only suggest checking the sign, without quoting zero.
    return (
        prices.AREA is PUBLIC
        and props["TIPUS_TRAM"] == "VM"
        and props["soloEnHorario"] == "0"
        and quote["reason"] == "partial"
        and props["ID_HORARIO"] in {"12", "13"}
        and props["ID_HORARIO1"] == props["ID_HORARIO"]
        and props["horario"] == props["horario1"] == WINDOWS[props["ID_HORARIO"]]
        and not vh_candidate(props)
        and all(
            day.weekday() == 6
            or end <= datetime.combine(day, time(8), start.tzinfo)
            or start >= datetime.combine(day, time(22), start.tzinfo)
            for day in _days(start, end)
        )
    )


def _spans(windows, start, end):
    """Clip literal B02 windows. Refuse ambiguous or missing civil boundaries."""
    spans = []
    cursor = start
    for pair in windows:
        a, b = [datetime.fromisoformat(t).replace(tzinfo=start.tzinfo) for t in pair]
        if any(t.utcoffset() != t.replace(fold=1).utcoffset() for t in (a, b)):
            return None
        a, b = max(a, start), min(b, end)
        if cursor < a:
            spans.append((cursor, a, "outside"))
        spans.append((a, b, "inside"))
        cursor = b
    if cursor < end:
        spans.append((cursor, end, "outside"))
    return spans


def _limited(spans, remaining):
    """Only confirmed regulated minutes consume the ceiling. No inferred restart."""
    for a, b, kind in spans:
        if kind != "inside" or remaining is None:
            yield a, b, kind
            continue
        if remaining > 0:
            stop = min(b, (instant(a) + timedelta(minutes=remaining)).astimezone(a.tzinfo))
            yield a, stop, kind
            remaining -= prices.minutes(a, stop)
            a = stop
        if a < b:
            yield a, b, "limit"


def timing(props, entries, quote, start, end, *, blocked, vh, detail):
    """Return one partition of the whole stay, keeping the summary compact for the map."""
    spans = None
    text = props.get("horario")
    resident = props["TIPUS_TRAM"] == "VR" and text in (RESIDENT_DAY, RESIDENT_ALL)
    bus = (
        props["TIPUS_TRAM"] == "BUS"
        and (props["ID_TARIFA"], props["tarifa"]) in {("72", "BUB4"), ("73", "BUA2")}
        and BUS.get(props["ID_HORARIO"]) == text
    )
    if (
        not blocked
        and (
            not props["incidencias"]
            or ((resident or bus) and props["incidencias"] == "color_mismatch")
        )
        and not season_mismatch(props, start.date())
        and len(entries) == 1
        and entries[0]["windows"] is not None
        and quote["reason"] not in {"unreadable", "beforeRate", "noRate"}
        and props["horario1"] == text
        and props["ID_HORARIO"] == props["ID_HORARIO1"]
    ):
        spans = _spans(entries[0]["windows"], start, end)
        gaps = []
        for day in _days(start, end):
            festive = prices.holiday(day)
            if festive is None or (
                festive
                and text not in (FULL_DAY, RESIDENT_ALL)
                and not text.endswith(" - inclòs festius")
            ):
                midnight = datetime.combine(day, time(), start.tzinfo)
                gaps.append((midnight, midnight + timedelta(days=1)))
            elif text == RESIDENT_DAY and day.weekday() > 4:
                gaps.append(
                    (
                        datetime.combine(day, time(8), start.tzinfo),
                        datetime.combine(day, time(20), start.tzinfo),
                    )
                )
            elif vh and day.weekday() < 5 and day.isoformat() >= VH["effective_at"]:
                gaps.append(
                    (
                        datetime.combine(day, time(20), start.tzinfo),
                        datetime.combine(day, time(22), start.tzinfo),
                    )
                )
        # Retain covered time on either side of a holiday or local exception.
        for left, right in gaps:
            fragments = []
            for a, b, kind in spans or ():
                if a >= right or b <= left:
                    fragments.append((a, b, kind))
                    continue
                if a < left:
                    fragments.append((a, left, kind))
                lo, hi = max(a, left), min(b, right)
                if fragments and fragments[-1][2] == "unknown" and fragments[-1][1] == lo:
                    lo = fragments.pop()[0]
                fragments.append((lo, hi, "unknown"))
                if b > right:
                    fragments.append((right, b, kind))
            spans = fragments
        if spans and quote.get("limit"):
            spans = list(_limited(spans, quote["limit"]))
    if not spans:
        spans = [(start, end, "unknown")]
    states = {"inside" if kind == "limit" else kind for _, _, kind in spans}
    state = next(iter(states)) if len(states) == 1 else "mixed"
    if "unknown" in states:
        state = "unknown"
    first = None
    if len(spans) > 1:
        at, _, kind = spans[1]
        first = {
            "at": at.isoformat(),
            "kind": {"inside": "start", "outside": "end", "limit": "limit", "unknown": "check"}[
                kind
            ],
        }
    hint = state == "outside" and _green_hint(props, quote, start, end)
    result = {"state": state, "first": first, "free_hint": hint}
    if resident or bus:
        result["basis"] = "reservation"
    if detail:
        result["parts"] = [
            {
                "start": a.isoformat(),
                "end": b.isoformat(),
                "minutes": prices.minutes(a, b),
                "state": kind,
            }
            for a, b, kind in spans
        ]
        if hint:
            result["free_source"] = SOURCES["AREA-VM"] | {
                "id": "area-verde#horarios",
                "reference_kind": "Consulta de la explicación general, sin fecha de vigencia",
            }
        if vh:
            result["vh_source"] = VH
    return result

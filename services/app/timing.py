"""Describe observed street hours without changing a price or a permission decision."""

from datetime import datetime, time, timedelta

from services.ingestion.area import PUBLIC, SOURCES, VH, WINDOWS, season_mismatch, vh_candidate
from services.rules.model import instant

from . import prices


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


def _spans(windows, start, end, limit):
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
        if limit and prices.minutes(a, b) > limit:
            # Only split the first continuous stay. The data cannot establish
            # whether the meter resets after a break or overnight.
            stop = (instant(a) + timedelta(minutes=limit)).astimezone(start.tzinfo)
            spans.extend(((a, stop, "inside"), (stop, b, "limit")))
        else:
            spans.append((a, b, "inside"))
        limit = None
        cursor = b
    if cursor < end:
        spans.append((cursor, end, "outside"))
    return spans


def timing(props, entries, quote, start, end, *, blocked, vh, detail):
    """Return one partition of the whole stay, keeping the summary compact for the map."""
    spans = None
    if (
        not blocked
        and not vh
        and not props["incidencias"]
        and not season_mismatch(props)
        and len(entries) == 1
        and entries[0]["windows"] is not None
        and quote["reason"] not in {"unreadable", "beforeRate", "noRate"}
        and all(
            festive is False or (festive is True and props["horario"].endswith(" - inclòs festius"))
            for festive in map(prices.holiday, _days(start, end))
        )
    ):
        spans = _spans(entries[0]["windows"], start, end, quote.get("limit"))
    if not spans:
        spans = [(start, end, "unknown")]
    states = {"inside" if kind == "limit" else kind for _, _, kind in spans}
    state = next(iter(states)) if len(states) == 1 else "mixed"
    first = None
    if len(spans) > 1:
        at, _, kind = spans[1]
        first = {
            "at": at.isoformat(),
            "kind": {"inside": "start", "outside": "end", "limit": "limit"}[kind],
        }
    hint = state == "outside" and _green_hint(props, quote, start, end)
    result = {"state": state, "first": first, "free_hint": hint}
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

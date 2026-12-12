"""Girona. Published street regimes for a non-resident, without assigning a curb."""

from datetime import date, datetime, timedelta

from services.rules.model import Calendar, Window, instant

REVIEWED = "2026-12-12"
REVIEW_BEFORE = date(2027, 1, 1)
SOURCES = {
    "hours": "https://web.girona.cat/mobilitat/aparcaments/zones/tarifes",
    "faq": "https://web.girona.cat/mobilitat/aparcaments/zones/faqs",
    "rates": "https://seu.girona.cat/cdn/dades/ordenances/ordfiscals2026.pdf#page=98",
    "traffic": "https://seu.girona.cat/cdn/dades/ordenances/_descarrega/Ordenanca-Circulacio.pdf#page=14",
    "dates": "https://seu.girona.cat/portal/girona_ca/ajuntament/calendari/index.html?__locale=ca",
    "access": "https://web.girona.cat/zbe/caracteristiques",
    "terms": "https://umat.girona.cat/legal.html",
}
# Local holidays differ from BCN. Saturdays are working days for these clocks.
DATES = {
    2026: "01-01 01-06 04-03 04-06 05-01 06-24 07-25 08-15 09-11 10-12 10-29 12-08 12-25 12-26",
    2027: "01-01 01-06 03-26 03-29 05-01 06-24 07-26 09-11 10-12 10-29 11-01 12-06 12-08 12-25",
}
CALENDAR = Calendar(
    date(2026, 1, 1),
    date(2028, 1, 1),
    frozenset(
        date.fromisoformat(f"{year}-{day}") for year, days in DATES.items() for day in days.split()
    ),
)
SIX = frozenset(range(6))
FIVE = frozenset(range(5))
SPLIT = (Window(570, 780, SIX, True), Window(1020, 1200, FIVE, True))
REGIMES = {
    "blue": (Window(570, 780, SIX, True), Window(960, 1200, SIX, True)),
    "blue_narcis": SPLIT,
    "green_pedreres": SPLIT,
    "green_guell": (Window(480, 1200, SIX, True),),
}


def warnings(places):
    """The municipal record itself can indicate restricted use in its address."""
    for p in places:
        if p["kind"] == "lot" and "CEDIT" in p["address"].upper():
            yield p


def _estimate(key, windows, start, end):
    """OF art. 6. Mobile payment, no nickel fractions. No session restart."""
    tz = start.tzinfo
    day = start.date()
    spans = []
    while day <= end.date():
        midnight = datetime.combine(day, datetime.min.time(), tz)
        if day not in CALENDAR.holidays:
            for w in windows:
                if day.weekday() not in w.weekdays:
                    continue
                a, b = (
                    max(start, midnight + timedelta(minutes=w.start)),
                    min(end, midnight + timedelta(minutes=w.end)),
                )
                if a < b:
                    spans.append(
                        {
                            "start": a.isoformat(),
                            "end": b.isoformat(),
                            "minutes": (instant(b) - instant(a)) // timedelta(minutes=1),
                        }
                    )
        day += timedelta(days=1)
    paid = sum(p["minutes"] for p in spans)
    cause = (
        "outside"
        if not spans
        else "limit"
        if paid > 120
        else "split"
        if len(spans) > 1
        else "ticket"
    )
    minimum = 35 if key.startswith("blue") else 40
    return {
        "periods": spans,
        "reason": cause,
        "regulated_minutes": paid,
        "fee_cents": 0 if not spans else max(minimum, paid * 2) if cause == "ticket" else None,
    }


def scenarios(start, end, *, today=None):
    """Descriptions for named regimes, with no geographic or permission inference."""
    delta = instant(end) - instant(start)
    if not timedelta() < delta <= timedelta(days=7):
        raise ValueError("duration")
    response = {
        "municipality": "GIR",
        "reviewed": REVIEWED,
        "sources": SOURCES,
        "regimes": {},
        "use": "unknown",
        "occupancy": "unknown",
        "access": "unknown",
        "cents": None,
    }
    last = (instant(end) - timedelta(minutes=1)).astimezone(start.tzinfo).date()
    if not CALENDAR.start <= start.date() <= last < CALENDAR.end:
        return response | {"reason": "calendar"}
    if (today or datetime.now(start.tzinfo).date()) >= REVIEW_BEFORE or last >= REVIEW_BEFORE:
        return response | {"reason": "review"}
    if delta > timedelta(hours=72):
        return response | {"reason": "duration"}
    return response | {
        "reason": "scenario",
        "regimes": {key: _estimate(key, windows, start, end) for key, windows in REGIMES.items()},
    }

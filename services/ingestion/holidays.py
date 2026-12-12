"""Compare Barcelona's published all-day events with the reviewed calendar."""

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import fetch
from .area import PUBLIC, SOURCES
from .provenance import record, side

START = "DTSTART;VALUE=DATE"
END = "DTEND;VALUE=DATE"
EVENT_FIELDS = {"UID", "DTSTAMP", START, END, "SUMMARY", "DESCRIPTION"}
HEADER_FIELDS = {"VERSION", "PRODID", "X-WR-CALNAME", "NAME", "CALSCALE"}


def parse(body, *, today=None):
    """Accept the municipal ICS profile only. No recurring, partial or cancelled events."""
    lines = re.sub(r"\r?\n[ \t]", "", body.decode("utf-8-sig")).splitlines()
    if not lines or lines[0] != "BEGIN:VCALENDAR" or lines[-1] != "END:VCALENDAR":
        raise ValueError("Calendario municipal incompleto")
    header, events, stamps, uids = {}, {}, {}, set()
    event = None
    for line in lines[1:-1]:
        if line == "BEGIN:VEVENT" and event is None:
            event = {}
        elif line == "END:VEVENT" and event is not None:
            if not (EVENT_FIELDS - {"DESCRIPTION"}) <= event.keys():
                raise ValueError("Falta información de un festivo")
            if not all(re.fullmatch(r"[0-9]{8}", event[key]) for key in (START, END)):
                raise ValueError("Fecha de festivo inesperada")
            day = date.fromisoformat(event[START])
            if date.fromisoformat(event[END]) - day != timedelta(days=1):
                raise ValueError("Festivo de duración inesperada")
            key, uid = day.isoformat(), event["UID"]
            if key in events or uid in uids:
                raise ValueError("Fecha o identificador de festivo repetido")
            stamp = datetime.strptime(event["DTSTAMP"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            stamps[key] = stamp.isoformat()
            events[key] = uid
            uids.add(uid)
            event = None
        else:
            key, _, value = line.partition(":")
            fields, allowed = (header, HEADER_FIELDS) if event is None else (event, EVENT_FIELDS)
            if key not in allowed or key in fields or not value.strip():
                raise ValueError("Formato de calendario municipal inesperado")
            fields[key] = value.strip()
    if (
        event is not None
        or not events
        or header.get("VERSION") != "2.0"
        or header.get("CALSCALE", "GREGORIAN") != "GREGORIAN"
    ):
        raise ValueError("Calendario municipal no reconocido")
    # The city publishes 14 holidays in each reviewed year. A moved day must
    # produce two discrepancies, while a truncated download cannot remove dates.
    current_year = (today or datetime.now(ZoneInfo("Europe/Madrid")).date()).year
    for year, days in PUBLIC["holidays"].items():
        count = sum(key[:4] == year for key in events)
        # A rolling feed can drop an entire past year, never a partial one.
        if not count and int(year) < current_year:
            continue
        if count < len(days):
            raise ValueError(f"Calendario de festivos incompleto para {year}")
    return events, stamps


def collect(*, today=None):
    body = fetch.download(fetch.FEST_ICS, "ics", limit=256 * 1024)
    retrieved = datetime.now(UTC).isoformat()
    events, stamps = parse(body, today=today)
    reviewed = SOURCES["FEST"]
    source = {
        "name": "Calendari de festius · ICS",
        "publisher": reviewed["publisher"],
        "url": reviewed["url"],
        "distribution_url": fetch.FEST_ICS,
        "terms_url": reviewed["terms"],
        "reference": max(stamps.values())[:10],
        "reference_kind": "Última marca de tiempo de los eventos ICS (DTSTAMP, UTC)",
        "event_dtstamps": stamps,
        "retrieved_at": retrieved,
        "effective_at": None,
        "sha256": fetch.archive(body),
    }
    return {"source": source, "events": events}


def conflicts(data):
    calendar = PUBLIC["holidays"]
    # A missing edition is not evidence that every holiday was removed.
    years = calendar.keys() & {day[:4] for day in data["events"]}
    reviewed = {f"{year}-{day}" for year in years for day in calendar[year]}
    return reviewed ^ {day for day in data["events"] if day[:4] in years}


def review(trace, data):
    registry = trace["sources"]
    registry["FEST"] = SOURCES["FEST"]
    registry["FEST-ICS"] = data["source"]
    for day in sorted(conflicts(data)):
        uid = data["events"].get(day)
        value, absent = f"{day} · festivo", f"{day} · no figura en la lista de festivos"
        issue = record(
            "holiday_calendar",
            "Contrastar calendario de festivos",
            side("FEST", f"{registry['FEST']['id']}/{day}", absent if uid else value),
            side("FEST-ICS", uid, value if uid else absent),
            registry,
        )
        trace["cases"][f"FEST-{day}"] = [issue]

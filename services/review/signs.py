"""Private field checks. OCR is a disposable draft, never a source or a rule."""

import json
import re
import shutil
import subprocess
from datetime import date
from threading import Lock
from zoneinfo import ZoneInfo

from services.ingestion.fetch import digest

from .community import validate, validate_hours
from .schedules import DAYS, parse

SIDES = {"odd": "Impares", "even": "Pares", "unknown": "Acera sin identificar"}
ARROWS = {
    "left": "←",
    "right": "→",
    "both": "↔",
    "none": "Sin flecha",
    "unknown": "Flecha sin identificar",
}
ANSWERS = {
    "absent": "No figura ese día",
    "missing": "Falta la señal",
    "temporary": "Restricción temporal",
    "unclear": "Lectura incompleta",
}
FIELDS = {
    "segment",
    "version",
    "stationary",
    "reviewed",
    "side",
    "arrow",
    "day",
    "date",
    "hours",
    "answer",
    "method",
}
MAX_SIDE = 1600
MAX_BYTES = 4 + MAX_SIDE**2
READER = Lock()
ZONE = ZoneInfo("Europe/Madrid")
EXCEPTION = re.compile(
    r"\b(?:except\w*|salvo|fora|fuera|festiu\w*|festiv\w*|vigília|víspera|"
    r"residents?|residentes?|autoritzat\w*|autorizad\w*|exclusi\w*|temporal\w*|"
    r"obres|obras|nocturn\w*|partits?|partidos?|del\s+\d+)\b",
    re.IGNORECASE,
)
WEEKDAY = re.compile(
    r"\b(?:dl|dt|dc|dj|dv|ds|dg|dilluns|dimarts|dimecres|dijous|divendres|"
    r"dissabtes?|diumenges?|lunes|martes|miércoles|jueves|viernes|sábados?|domingos?)\b",
    re.IGNORECASE,
)
ARROW_HINTS = {
    "both": r"↔|⇔|<[-=]+>|ambos sentidos|tots dos sentits",
    "left": r"←|⇐|<[-=]+|izquierda|esquerra",
    "right": r"→|⇒|[-=]+>|derecha|dreta",
}
STAMP = re.compile(r"(?<![\d:])([01]?\d|2[0-3])(?:[:.]([0-5]\d)|\s*h\b)(?![\d:])", re.IGNORECASE)


def executable():
    # Finder does not always include Homebrew in PATH.
    return shutil.which("tesseract") or shutil.which(
        "tesseract", path="/opt/homebrew/bin:/usr/local/bin"
    )


def draft(text):
    """Offer one or two precise spans as editable suggestions. Never infer the day or side."""
    matches = list(STAMP.finditer(text))
    hours = [f"{int(m[1]):02}:{m[2] or '00'}" for m in matches]
    arrows = []
    rest = text
    for key, pattern in ARROW_HINTS.items():
        if re.search(pattern, rest, re.IGNORECASE):
            arrows.append(key)
            rest = re.sub(pattern, " ", rest, flags=re.IGNORECASE)
    warning = None
    if EXCEPTION.search(text):
        warning = "exception"
    elif len(arrows) > 1:
        warning = "arrows"
    elif matches and WEEKDAY.search(text[matches[0].end() :]):
        warning = "days"
    elif re.search(r"\d[.:]\d|\d\s*h\b", STAMP.sub(" ", text), re.IGNORECASE):
        warning = "invalid"
    else:
        try:
            validate_hours("hours", hours)
        except ValueError:
            warning = "overlap" if len(hours) == 4 and hours[2] < hours[1] else "invalid"
    return {
        "text": text,
        "hours": [] if warning else hours,
        "arrow_hint": arrows[0] if len(arrows) == 1 else None,
        "warning": warning,
    }


def scan(data):
    # The browser sends only an 8-bit grey raster with two big-endian uint16 dimensions.
    # No uploaded path, metadata, image decoder or user-controlled command line.
    width = int.from_bytes(data[:2], "big")
    height = int.from_bytes(data[2:4], "big")
    if min(width, height) < 20 or max(width, height) > MAX_SIDE or len(data) != 4 + width * height:
        raise ValueError("raster")
    program = executable()
    if not program:
        raise ValueError("noReader")
    if not READER.acquire(blocking=False):
        raise ValueError("busy")
    try:
        result = subprocess.run(
            [program, "stdin", "stdout", "--oem", "1", "--psm", "6"],
            input=f"P5\n{width} {height}\n255\n".encode() + data[4:],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("scanFailed") from exc
    finally:
        READER.release()
    text = result.stdout.decode("utf-8", errors="replace").strip()
    if not text or len(text) > 1024:
        raise ValueError("retry")
    return draft(text)


def place(ledger, segment):
    row = ledger.db.execute(
        "SELECT * FROM segments WHERE segment=? AND address IS NOT NULL", (segment,)
    ).fetchone()
    if not row or not re.fullmatch(r"[0-9]{1,14}", segment):
        raise ValueError("unknownSegment")
    return {
        "segment": segment,
        "address": row["address"],
        "area": row["area"],
        "version": ledger.latest()["version"],
        "today": ledger.clock().astimezone(ZONE).date().isoformat(),
        "reader": bool(executable()),
    }


def reading(note, props, loc):
    """Only compare one ordinary weekday on the primary B02 record."""
    if note["geometry"] != loc[2]:
        return "moved"
    if note["side"] == "unknown" or note["arrow"] == "unknown":
        return "uncertain"
    if note["answer"] not in ("hours", "absent"):
        return "uncertain"
    try:
        expected = parse(props.get("horario") or "")[int(note["day"])]
    except ValueError:
        return "uncertain"
    times = note["hours"]
    observed = [a + "–" + b for a, b in zip(times[::2], times[1::2], strict=True)]
    return "same_hours" if expected == observed else "different"


def compare_note(ledger, note, props, loc, trace, *, actor):
    from .store import encode

    source = trace["sources"]["B02"]
    segment = note["segment"]
    side = SIDES[note["side"]]
    day = DAYS[int(note["day"])]
    category = f"sign:{note['side']}:{note['day']}"
    key = f"BCN:{segment}:{category}"
    checksum = digest(encode(note).encode())
    reference = (source.get("reference") or "")[:10]
    newer = None
    if reference and reference != note["date"]:
        newer = "B02" if reference > note["date"] else "FIELD"
    times = note["hours"]
    value = " y ".join(a + "–" + b for a, b in zip(times[::2], times[1::2], strict=True))
    value = value or ANSWERS[note["answer"]]
    outcome = reading(note, props, loc)
    local = {
        "name": "Señal observada en la calle",
        "publisher": "Equipo local · "
        + ("Transcripción revisada con OCR" if note["method"] == "ocr" else "Transcripción manual"),
        "reference_kind": "Día de observación en Barcelona",
        "reference": note["date"],
        "effective_at": None,
        "sha256": checksum,
    }
    issue = {
        "issue": category,
        "field": f"Señal · {side} · {day}",
        "left": {
            "source": "B02",
            "record_id": props.get("ID_HORARIO"),
            "value": props.get("horario"),
        },
        "right": {
            "source": "FIELD",
            "record_id": checksum,
            "value": f"{side} · {ARROWS[note['arrow']]} · {day} · {value}",
        },
        "note": note,
        "field_source": local,
        "comparison": outcome,
        "newest_reference": newer,
        "newest_effective": None,
        "status": "pending_review",
    }
    ledger._observe(
        key,
        segment,
        issue,
        loc,
        {"version": trace["version"], "sources": {"B02": source, "FIELD": local}},
        actor=actor,
    )
    return {"id": key, "comparison": outcome}


def record(ledger, city, body):
    """Only confirmed structured fields may leave the transient transcription."""
    validate(body, FIELDS)
    validate_hours(body["answer"], body["hours"])
    if (
        body["reviewed"] is not True
        or body["day"] not in {str(n) for n in range(7)}
        or body["arrow"] not in ARROWS
        or body["method"] not in ("manual", "ocr")
        or date.fromisoformat(body["date"]).isoformat() != body["date"]
    ):
        raise ValueError("invalid")
    with ledger.db:
        ledger.db.execute("BEGIN IMMEDIATE")
        segment = body["segment"]
        info = place(ledger, segment)
        if body["version"] != info["version"] or city.version != body["version"]:
            raise ValueError("stale")
        if body["date"] > info["today"] or segment not in city.addresses:
            raise ValueError("invalid")
        loc = tuple(
            ledger.db.execute(
                "SELECT address,area,geometry FROM segments WHERE segment=?", (segment,)
            ).fetchone()
        )
        note = {k: v for k, v in body.items() if k not in ("stationary", "reviewed")} | {
            "geometry": loc[2]
        }
        trace = {"version": city.version, "sources": city.sources}
        return compare_note(ledger, note, city.addresses[segment], loc, trace, actor="field")


def advance(ledger, trace, locations, seen):
    """Recheck the last field note on each curb/day. Never reassign it by proximity."""
    rows = ledger.db.execute("""SELECT id,issue FROM field_evidence WHERE rowid IN
            (SELECT MAX(rowid) FROM field_evidence GROUP BY id)""").fetchall()
    for row in rows:
        note = json.loads(row["issue"])["note"]
        segment = note["segment"]
        if segment in locations:
            compare_note(
                ledger,
                note,
                trace["_properties"][segment],
                locations[segment],
                trace,
                actor="import",
            )
            seen.add(row["id"])

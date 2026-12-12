"""Conservative DUM text comparison for choosing a question, never a rule."""

import re

DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
CLOCK = r"(?:[01]\d|2[0-3]):[0-5]\d"
SPAN = rf"{CLOCK} a {CLOCK}"
PATTERN = re.compile(rf"de Dl a (Dv|Ds|Dg) de ({SPAN}(?: i de {SPAN})?)(?:, Ds (?:de )?({SPAN}))?")


def parse(text):
    match = PATTERN.fullmatch(" ".join(text.split()))
    if not match:
        raise ValueError
    last, normal, extra = match.groups()
    if extra and last != "Dv":
        raise ValueError
    pattern = [normal] * {"Dv": 5, "Ds": 6, "Dg": 7}[last]
    if extra:
        pattern.append(extra)
    week = [[] for _ in DAYS]
    for i, spans in enumerate(pattern):
        previous = ""
        for span in spans.split(" i de "):
            start, end = span.split(" a ")
            if start >= end or start < previous:
                raise ValueError
            week[i].append(f"{start}–{end}")
            previous = end
    return week


def minutes(spans):
    """Weekly exposure for triage only. No holiday or pricing assumptions."""
    result = set()
    for span in spans:
        start, end = (int(t[:2]) * 60 + int(t[3:]) for t in span.split("–"))
        result.update(range(start, end))
    return result


def compare(left, right):
    # Test the extra-zero hypothesis separately. Preserve the supplied records verbatim.
    texts = [re.sub(r":000\b", ":00", text) for text in (left, right)]
    try:
        a, b = map(parse, texts)
    except ValueError:
        return {"kind": "unknown", "day": None}
    changed = [i for i in range(7) if a[i] != b[i]]
    if not changed:
        return {"kind": "format", "day": None}
    index = changed[0]
    return {
        "kind": "tentative" if texts != [left, right] else "different",
        "day": DAYS[index],
        "left": a[index],
        "right": b[index],
        "days": [DAYS[i] for i in changed],
        "minutes_per_week": sum(len(minutes(a[i]) ^ minutes(b[i])) for i in changed),
    }

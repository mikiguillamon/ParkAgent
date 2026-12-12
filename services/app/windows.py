"""Literal B02 schedules. Never infer the next use from the end of a reservation."""

from datetime import timedelta
from functools import lru_cache

from services.review.schedules import parse

FULL_DAY = "de Dl a Dg  de 00:00 a 24:00, inclòs festius"
RESIDENT_DAY = "de Dl a Dv de 08:00 a 20:00. Exclusiu resident 08:00 a 20:00"
RESIDENT_ALL = "de Dl a Dv  de 08:00 a 20:00 exclusiu resident de 0 a 24"


@lru_cache(maxsize=256)
def week(text):
    if not text:
        return None
    if text in (FULL_DAY, RESIDENT_ALL):
        return ((("00:00", "24:00"),),) * 7
    if text == RESIDENT_DAY:
        # The second clause explicitly describes the reservation. Weekend
        # daytime and holidays need separate checks in timing().
        return ((("08:00", "20:00"),),) * 7
    try:
        days = parse(text.removesuffix(" - inclòs festius"))
    except ValueError:
        return None
    return tuple(tuple(tuple(s.split("–")) for s in spans) for spans in days)


def observed_windows(text, start, end):
    weekly = week(text)
    if weekly is None:
        return None
    matches = []
    day = start.date()
    a0, b0 = (d.isoformat(timespec="minutes")[:16] for d in (start, end))
    while day <= end.date():
        for begin, stop in weekly[day.weekday()]:
            a = f"{day}T{begin}"
            b = f"{day + timedelta(days=1)}T00:00" if stop == "24:00" else f"{day}T{stop}"
            if a < b0 and b > a0:
                if matches and matches[-1][1] == a:
                    matches[-1][1] = b
                else:
                    matches.append([a, b])
        day += timedelta(days=1)
    return matches

"""Read complete multi-row B11 timetables in local civil time."""

import re
from dataclasses import dataclass
from datetime import timedelta

NAMES = ("dilluns", "dimarts", "dimecres", "dijous", "divendres", "dissabte", "diumenge")
INDEX = {name: i for i, name in enumerate(NAMES)} | {"dissabtes": 5, "diumenges": 6}
DAY = "(?:" + "|".join(sorted(INDEX, key=len, reverse=True)) + ")"
DAYS = re.compile(
    rf"(de {DAY} a {DAY}|{DAY}(?:, {DAY})*(?: i {DAY})?|tots els dies|(?:i )?festius)"
    r"( i festius| excepte festius)? "
)
CLOCK = r"(?:[01]?[0-9]|2[0-3])(?:[.:][0-5][0-9])?"
SPAN = re.compile(rf"de ({CLOCK})(?: h)? a ({CLOCK}|24(?:[.:]00)?) h")
MIDNIGHT = 24 * 60
type Spans = tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class GarageWeek:
    # None means there is no applicable row. An empty tuple means explicitly closed.
    days: tuple[Spans | None, ...]
    holidays: tuple[Spans | None, ...]

    def covers(self, start, end, holiday):
        """Check two instants in one opening, including a previous night's spillover."""
        day = start.date()
        festive = holiday(day)
        if festive is None or day != end.date():
            return None
        today = (self.holidays if festive else self.days)[day.weekday()]
        a = start.hour * 60 + start.minute
        b = end.hour * 60 + end.minute
        if any(left <= a <= b < right for left, right in today or ()):
            return True
        previous = self.days[day.weekday() - 1]
        prior_holiday = self.holidays[day.weekday() - 1]
        # Do not project ordinary overnight hours onto or out of a holiday.
        if any(stop > MIDNIGHT + a for _, stop in (previous or ()) + (prior_holiday or ())):
            if festive or holiday(day - timedelta(days=1)) is not False:
                return None
            if previous and b < previous[-1][1] - MIDNIGHT:
                return True
        return False if today is not None else None


def _weekdays(label):
    if label == "tots els dies":
        return range(7)
    days = [INDEX[name] for name in re.findall(DAY, label)]
    if label.startswith("de "):
        if days[0] >= days[1]:
            return []
        return range(days[0], days[1] + 1)
    return days


def _minutes(clock):
    hour, _, minute = clock.replace(".", ":").partition(":")
    return int(hour) * 60 + int(minute or 0)


def parse_week(text):
    """Consume every clause. An exception, repeated day or unfinished row rejects the text."""
    days = [None] * 7
    holidays = None
    excluded = set()
    pos = 0
    while pos < len(text):
        row = DAYS.match(text, pos)
        if not row:
            return None
        label, special = row.groups()
        holiday_row = label in {"festius", "i festius"}
        indexes = _weekdays(label)
        if (holiday_row and (special or not pos)) or (not holiday_row and not indexes):
            return None
        pos = row.end()
        spans = []
        while True:
            span = SPAN.match(text, pos)
            if not span:
                return None
            a, b = map(_minutes, span.groups())
            if a == b or (spans and a < spans[-1][1]):
                return None
            spans.append((a, b if b > a else b + MIDNIGHT))
            pos = span.end()
            if not text.startswith(" i de ", pos):
                break
            pos += len(" i ")
        for day in indexes:
            if days[day] is not None:
                return None
            days[day] = tuple(spans)
        if holiday_row or special == " i festius" or (label == "tots els dies" and not special):
            if holidays is not None:
                return None
            holidays = tuple(spans)
        elif special == " excepte festius":
            excluded.update(indexes)
        if pos < len(text):
            if text[pos] != " ":
                return None
            pos += 1
    if not pos:
        return None
    if holidays is not None:
        festive = (holidays,) * 7
    else:
        festive = tuple(() if i in excluded else None for i in range(7))
    return GarageWeek(tuple(days), festive)

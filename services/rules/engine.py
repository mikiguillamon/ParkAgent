"""Reference implementation for minute-resolution, single-segment queries."""

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from .model import Calendar, Decision, Interval, Profile, Rule, Segment, Status, Use, instant

MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class Finding:
    status: Status
    reason: str
    evidence: tuple[str, ...] = ()
    action: str | None = None
    hourly_cents: int | None = None


def applies(rule: Rule, local: datetime, calendar: Calendar | None) -> bool | None:
    unresolved = False
    for window in rule.windows:
        day = window.anchor(local)
        if day is None:
            continue
        if not window.exclude_holidays:
            return True
        if not calendar or not calendar.start <= day < calendar.end:
            unresolved = True
        elif day not in calendar.holidays:
            return True
    return None if unresolved else False


def assess(rule: Rule, profile: Profile, minutes: int) -> Finding:
    ref = (rule.evidence,)
    if rule.use == Use.BAN:
        return Finding(Status.PROHIBITED, "BAN", ref)
    if rule.use == Use.BUS:
        return Finding(Status.PROHIBITED, "BUS_ONLY", ref)
    if rule.use == Use.LOADING:
        if profile.vehicle != "goods" or not profile.loading or profile.authorized is False:
            return Finding(Status.PROHIBITED, "LOADING_ONLY", ref)
        if profile.authorized is None:
            return Finding(Status.UNKNOWN, "LOADING_AUTHORIZATION_UNKNOWN", ref)
    if rule.use == Use.RESIDENT and profile.resident_sector != rule.sector:
        return Finding(Status.PROHIBITED, "RESIDENT_SECTOR_REQUIRED", ref)
    if rule.limit_minutes is not None and minutes > rule.limit_minutes:
        return Finding(Status.PROHIBITED, "DURATION_EXCEEDED", ref)
    if rule.use == Use.FREE:
        return Finding(Status.COMPATIBLE, "EXPLICIT_FREE_USE", ref, hourly_cents=0)
    if rule.use == Use.PAID:
        rate = dict(rule.hourly_cents).get(profile.badge)
        reason = "TICKET_REQUIRED" if rate is not None else "TARIFF_UNKNOWN"
        return Finding(Status.CONDITIONAL, reason, ref, "obtain_ticket", rate)
    if rule.use == Use.LOADING:
        return Finding(Status.CONDITIONAL, "LOADING_VALIDATION", ref, "validate_loading")
    if rule.use == Use.RESIDENT:
        return Finding(Status.CONDITIONAL, "DECLARED_RESIDENCE", ref, "confirm_permit")
    raise ValueError(f"Uso no soportado: {rule.use}")


def resolve(
    segment: Segment, profile: Profile, now: datetime, local: datetime, used: Counter[str]
) -> Finding:
    if not segment.covered:
        return Finding(Status.OUTSIDE, "NO_COVERAGE")
    if not segment.reviewed:
        return Finding(Status.UNKNOWN, "UNREVIEWED_DATA")
    if not segment.scope_confirmed:
        return Finding(Status.UNKNOWN, "AMBIGUOUS_CURB")
    active = []
    uncertain = []
    for rule in segment.rules:
        if not rule.valid_from.astimezone(UTC) <= now < rule.valid_until.astimezone(UTC):
            continue
        match = applies(rule, local, segment.calendar)
        if match is None or (match and not rule.available):
            uncertain.append(rule.evidence)
        elif match:
            active.append(rule)
    overrides = sorted(r.evidence for r in active if r.use == Use.TEMPORARY_BAN)
    if overrides:
        return Finding(Status.PROHIBITED, "TEMPORARY_BAN", tuple(overrides))
    refs = tuple(sorted(uncertain + [r.evidence for r in active]))
    if uncertain:
        withdrawn = any(not r.available and r.evidence in uncertain for r in segment.rules)
        return Finding(Status.UNKNOWN, "WITHDRAWN" if withdrawn else "CALENDAR_INCOMPLETE", refs)
    if not active:
        return Finding(Status.UNKNOWN, "NO_EFFECTIVE_RULE")
    if len(active) > 1:
        return Finding(Status.UNKNOWN, "CONFLICTING_RULES", refs)
    rule = active[0]
    used[rule.evidence] += 1
    finding = assess(rule, profile, used[rule.evidence])
    if segment.review_holds and finding.status in (Status.COMPATIBLE, Status.CONDITIONAL):
        return Finding(Status.UNKNOWN, "PENDING_REVIEW", refs + segment.review_holds)
    return finding


def evaluate(
    segment: Segment, profile: Profile, arrival: datetime, departure: datetime
) -> Decision:
    begin, end = instant(arrival), instant(departure)
    if not timedelta(0) < end - begin <= timedelta(days=7):
        raise ValueError("Estancia inválida o superior a 168 horas")
    zone = ZoneInfo(segment.timezone)
    used, charges = Counter(), Counter()
    complete_price = True
    runs = []
    now = begin
    # Walk real minutes in UTC. Civil minutes may repeat or disappear on DST changes.
    while now < end:
        current = resolve(segment, profile, now, now.astimezone(zone), used)
        if not runs or runs[-1][1] != current:
            runs.append((now, current))
        if current.hourly_cents is None:
            complete_price = False
        else:
            charges[current.evidence] += current.hourly_cents
        now += MINUTE

    # Allocate the rounded charge incrementally per rule. Splitting one session
    # across a pause cannot add a cent through a second round-up.
    allocated = Counter()
    parts = []
    for i, (start, f) in enumerate(runs):
        stop = runs[i + 1][0] if i + 1 < len(runs) else end
        cents = None
        if f.hourly_cents is not None:
            previous = allocated[f.evidence]
            allocated[f.evidence] += (stop - start) // MINUTE * f.hourly_cents
            cents = (allocated[f.evidence] + 59) // 60 - (previous + 59) // 60
        action = "move" if f.status == Status.PROHIBITED else f.action
        if f.status in (Status.UNKNOWN, Status.OUTSIDE):
            action = "check"
        parts.append(
            Interval(
                start.astimezone(zone),
                stop.astimezone(zone),
                f.status,
                f.reason,
                f.evidence,
                action,
                cents,
            )
        )
    intervals = tuple(parts)
    states = {v.status for v in intervals}
    status = next(
        s
        for s in (
            Status.PROHIBITED,
            Status.UNKNOWN,
            Status.OUTSIDE,
            Status.CONDITIONAL,
            Status.COMPATIBLE,
        )
        if s in states
    )
    # Demonstration convention: prorate minutes, round up once per rule to whole cents.
    known = sum((amount + 59) // 60 for amount in charges.values()) if charges else None
    total = known if complete_price else None
    action = next((v for v in intervals if v.action), None)
    warnings = ["CHECK_LOCAL_SIGNS", "TEMPORARY_COVERAGE_INCOMPLETE"]
    if segment.nearby_works:
        warnings.append("NEARBY_WORKS")
    if segment.review_holds:
        warnings.append("PENDING_REVIEW")
    return Decision(
        segment.id,
        segment.version,
        segment.timezone,
        status,
        intervals,
        total,
        next((v.start for v in intervals if v.status == Status.PROHIBITED), None),
        intervals[1].start if len(intervals) > 1 else None,
        tuple(warnings),
        first_action_at=action.start if action else None,
        first_action=action.action if action else None,
        known_cents=known,
        free_verified=status == Status.COMPATIBLE and total == 0 and not action,
    )


def first_window(segment, profile, arrival, duration_minutes, *, horizon_minutes=10080):
    """First complete, actionable reviewed stay. A new search never assumes a return.

    Scan the UTC horizon once, independently of any previous parking session.
    The limit belongs to the rule across all of its windows, including split days.
    """
    if not (
        type(duration_minutes) is int
        and type(horizon_minutes) is int
        and 1 <= duration_minutes <= horizon_minutes <= 10080
    ):
        raise ValueError("Ventana inválida")
    start = instant(arrival)
    zone = ZoneInfo(segment.timezone)
    limits = {r.evidence: r.limit_minutes for r in segment.rules if r.limit_minutes}
    history = []
    counts = Counter()
    invalid = 0
    for i in range(horizon_minutes):
        now = start + i * MINUTE
        finding = resolve(segment, profile, now, now.astimezone(zone), Counter())
        key = (
            finding.evidence[0]
            if finding.hourly_cents is not None
            and finding.status in (Status.COMPATIBLE, Status.CONDITIONAL)
            else None
        )
        history.append(key)
        counts[key] += 1
        invalid += int(key in limits and counts[key] == limits[key] + 1)
        if i >= duration_minutes:
            old = history[i - duration_minutes]
            invalid -= int(old in limits and counts[old] == limits[old] + 1)
            counts[old] -= 1
        if i + 1 >= duration_minutes and not counts[None] and not invalid:
            stop = now + MINUTE
            return evaluate(segment, profile, stop - duration_minutes * MINUTE, stop)
    return None

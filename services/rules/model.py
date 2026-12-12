from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo


class Status(StrEnum):
    COMPATIBLE = "compatible_known_rules"
    CONDITIONAL = "conditional"
    PROHIBITED = "prohibited"
    UNKNOWN = "unknown"
    OUTSIDE = "out_of_coverage"


class Use(StrEnum):
    FREE = "free_verified"
    PAID = "paid_rotation"
    LOADING = "loading"
    RESIDENT = "resident_only"
    BAN = "no_parking"
    TEMPORARY_BAN = "confirmed_temporary_ban"
    BUS = "bus_only"


def instant(value: datetime) -> datetime:
    if value.utcoffset() is None or value.second or value.microsecond:
        raise ValueError("Se requiere fecha y hora con zona y precisión de minutos")
    utc = value.astimezone(UTC)
    if utc.second or utc.microsecond:
        raise ValueError("El desfase debe ser un múltiplo de un minuto")
    if utc.astimezone(value.tzinfo).replace(tzinfo=None) != value.replace(tzinfo=None):
        raise ValueError("Hora local inexistente")
    return utc


def parse_local(value: str, timezone: str) -> datetime:
    """Require the UTC offset to disambiguate both occurrences of an autumn hour."""
    local = datetime.fromisoformat(value)
    actual = instant(local).astimezone(ZoneInfo(timezone))
    if actual.utcoffset() != local.utcoffset():
        raise ValueError("El desfase indicado no corresponde a la hora local")
    return actual


@dataclass(frozen=True)
class Profile:
    vehicle: str
    badge: str | None = None
    loading: bool = False
    authorized: bool | None = None
    resident_sector: str | None = None

    def __post_init__(self):
        if self.vehicle not in {"car", "goods"}:
            raise ValueError("Vehículo no soportado")
        if self.badge not in {None, "0", "ECO", "B", "C", "none"}:
            raise ValueError("Distintivo desconocido")
        if type(self.loading) is not bool or (
            self.authorized is not None and type(self.authorized) is not bool
        ):
            raise ValueError("Datos de reparto inválidos")


@dataclass(frozen=True)
class Window:
    start: int = 0
    end: int = 1440
    weekdays: frozenset[int] = frozenset(range(7))
    exclude_holidays: bool = False

    def __post_init__(self):
        if (
            type(self.start) is not int
            or type(self.end) is not int
            or type(self.exclude_holidays) is not bool
            or not 0 <= self.start < 1440
            or not 0 <= self.end <= 1440
            or self.start == self.end
            or not self.weekdays
            or not self.weekdays <= frozenset(range(7))
        ):
            raise ValueError("Ventana horaria inválida")

    def anchor(self, local: datetime) -> date | None:
        """A night window belongs to the day when it started."""
        minute = local.hour * 60 + local.minute
        day = local.date()
        if self.end < self.start:
            if minute < self.end:
                day -= timedelta(days=1)
            elif minute < self.start:
                return None
        elif not self.start <= minute < self.end:
            return None
        return day if day.weekday() in self.weekdays else None


@dataclass(frozen=True)
class Calendar:
    start: date
    end: date  # exclusive
    holidays: frozenset[date]


@dataclass(frozen=True)
class Rule:
    evidence: str
    use: Use
    valid_from: datetime
    valid_until: datetime
    windows: tuple[Window, ...] = (Window(),)
    limit_minutes: int | None = None
    # Synthetic hourly model. Each price must match the vehicle badge explicitly.
    hourly_cents: tuple[tuple[str, int], ...] = ()
    sector: str | None = None
    available: bool = True

    def __post_init__(self):
        if (
            not self.evidence
            or not self.windows
            or not isinstance(self.use, Use)
            or type(self.available) is not bool
        ):
            raise ValueError("Regla sin evidencia, uso o ventanas")
        if instant(self.valid_from) >= instant(self.valid_until):
            raise ValueError("Vigencia inválida")
        if self.limit_minutes is not None and (
            type(self.limit_minutes) is not int or self.limit_minutes <= 0
        ):
            raise ValueError("Límite inválido")
        if self.use == Use.RESIDENT and not self.sector:
            raise ValueError("Falta sector de residente")
        if self.hourly_cents and self.use != Use.PAID:
            raise ValueError("Importes sin regla de pago")
        if len(dict(self.hourly_cents)) != len(self.hourly_cents) or any(
            type(cents) is not int or cents < 0 or badge not in {"0", "ECO", "B", "C", "none"}
            for badge, cents in self.hourly_cents
        ):
            raise ValueError("Importe ambiguo o inválido")


@dataclass(frozen=True)
class Segment:
    id: str
    version: str
    rules: tuple[Rule, ...] = ()
    timezone: str = "Europe/Madrid"
    calendar: Calendar | None = None
    covered: bool = True
    scope_confirmed: bool = False
    reviewed: bool = False
    nearby_works: bool = False
    review_holds: tuple[str, ...] = ()

    def __post_init__(self):
        flags = (self.covered, self.scope_confirmed, self.reviewed, self.nearby_works)
        if any(type(value) is not bool for value in flags):
            raise ValueError("Se requieren indicadores de revisión explícitos")
        if (
            not self.version
            or not self.id
            or len({r.evidence for r in self.rules}) != len(self.rules)
        ):
            raise ValueError("Falta identificador, versión o evidencia única por regla")


@dataclass(frozen=True)
class Interval:
    start: datetime
    end: datetime
    status: Status
    reason: str
    evidence: tuple[str, ...] = ()
    action: str | None = None
    cents: int | None = None


@dataclass(frozen=True)
class Decision:
    segment_id: str
    dataset_version: str
    timezone: str
    status: Status
    intervals: tuple[Interval, ...]
    estimated_cost_cents: int | None
    first_prohibited_at: datetime | None
    next_change_at: datetime | None
    warnings: tuple[str, ...]
    occupancy: str = "unknown"
    access: str = "unknown"
    engine_version: str = "0.2.0"
    first_action_at: datetime | None = None
    first_action: str | None = None
    known_cents: int | None = None
    free_verified: bool = False

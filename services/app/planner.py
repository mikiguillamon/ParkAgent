"""Join the read-only, versioned street index with the live review ledger per query."""

import gzip
import json
import re
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import shapely as geo

from services.ingestion import current, holidays
from services.ingestion.area import SOURCES, season_mismatch, validate_tables
from services.ingestion.curbs import (
    aligned_dum,
    free_records,
    mixed_context,
    other_reservations,
    read_checks,
    reservation_conflict,
)
from services.ingestion.fetch import PIN, read_checked
from services.ingestion.parking import CUT, catalog
from services.ingestion.parking_refs import CITY, LIMIT, REFERENCE
from services.review.community import Community
from services.rules.demo import synthetic
from services.rules.engine import evaluate
from services.rules.model import Profile, Segment

from . import assessment, evidence, off_hours
from .prices import garage_budget, garage_price
from .streets import ORIGIN, SCALE, graph, screen
from .timing import vh_conflict
from .windows import observed_windows

ZONE = ZoneInfo("Europe/Madrid")


def local_time(value):
    """The browser sends Barcelona wall time even when the device is elsewhere."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", value):
        raise ValueError("date")
    try:
        civil = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("date") from exc
    if not 2000 <= civil.year <= 2100:
        raise ValueError("date")
    candidates = {civil.replace(tzinfo=ZONE, fold=f).astimezone(UTC) for f in (0, 1)}
    valid = [d for d in candidates if d.astimezone(ZONE).replace(tzinfo=None) == civil]
    if len(valid) != 1:
        raise ValueError("dst")
    return valid[0].astimezone(ZONE)


def period(body):
    start, end = local_time(body["start"]), local_time(body["end"])
    if not timedelta(0) < end.astimezone(UTC) - start.astimezone(UTC) <= timedelta(days=7):
        raise ValueError("duration")
    return start, end


def params(body):
    start, end = period(body)
    if (
        body["profile"] not in ("visitor", "delivery")
        or body["badge"] not in ("0", "ECO", "C", "B", "none")
        or type(body["authorized"]) is not bool
        or type(body.get("loading", True)) is not bool
        or body.get("deliveryCar", "no") not in ("yes", "no")
        or body.get("residence", "none") not in ("none", "local", "other")
    ):
        raise ValueError("vehicle")
    goods = body["profile"] == "delivery"
    profile = Profile(
        "goods" if goods and body.get("deliveryCar") != "yes" else "car",
        badge=body["badge"],
        loading=goods and body.get("loading", True),
        resident_sector=body.get("residence", "none"),
        authorized=goods and body["authorized"],
    )
    return profile, start, end


def simulate(body):
    if body.get("example") not in ("dum", "pago"):
        raise ValueError("example")
    decision = evaluate(synthetic(body["example"]), *params(body))
    return {**asdict(decision), "synthetic": True}


def window_state(entries):
    windows = [entry["windows"] for entry in entries]
    if any(w is None for w in windows):
        state = "unreadable"
    elif any(e["source"] == "B08" and e["windows"] != windows[0] for e in entries):
        state = "conflict"
    else:
        state = "overlaps" if any(windows) else "outside"
    return state


def neighborhoods():
    file = next(f for f in json.loads(PIN.read_bytes())["files"] if f["source_id"] == "BCN-BAR")
    results = []
    for row in json.loads(read_checked(file)):
        shape = geo.from_wkt(row["geometria_wgs84"])
        center = shape.representative_point()
        results.append(
            {
                "name": row["nom_barri"],
                "point": screen(center.x, center.y),
                "rings": [
                    [screen(*xy) for xy in ring.coords]
                    for ring in geo.get_rings(geo.get_parts(shape))
                ],
            }
        )
    return results


def pack(data):
    return gzip.compress(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(),
        compresslevel=5,
        mtime=0,
    )


class City:
    def __init__(self, base, parking_dir=CUT):
        trace = json.loads((base / "discrepancias.json").read_bytes())
        layer = json.loads((base / "tramos.geojson").read_bytes())
        self.version = trace["version"]
        if layer["version"] != self.version:
            raise ValueError("stale")
        self.sources = trace["sources"]
        validate_tables(self.sources)
        self.cases = trace["cases"]
        self.addresses = {}
        self.evidence = {}
        self.street_date = None
        self.checks = {}
        for file in sorted((base / "via").glob("*/evidencias.json"), reverse=True):
            body = file.read_bytes()
            street = json.loads(body)
            if street["metadata"]["base"] == self.version:
                self.checks = read_checks(trace, file, body, street)
                self.evidence = street["by_segment"]
                self.sources.update(street["sources"])
                self.street_date = street["metadata"]["as_of"]
                break
        if not self.checks and "checks_sha256" in trace:
            raise ValueError("Falta el contraste del inventario activo")
        self.calendar_conflicts = (
            holidays.conflicts(self.checks["calendar"]) if self.checks else set()
        )
        self.changed = {}
        roads, blocks, meta = graph()
        segments = []
        for feature in layer["features"]:
            p = feature["properties"]
            uid = p["ID_TRAM"]
            if not p["barrio"] or "check_geometry" in p["incidencias"] or not p.get("ADREÇA"):
                continue
            lines = [
                [screen(*point) for point in line] for line in feature["geometry"]["coordinates"]
            ]
            if not lines or not any(line[0] != line[-1] for line in lines):
                continue
            self.addresses[uid] = p
            if cases := current.holds(p, self.checks):
                self.changed[uid] = cases
            evidence = self.evidence.get(uid, {})
            segments.append(
                {
                    "id": uid,
                    "area": p["barrio"],
                    "address": p["ADREÇA"],
                    "zone": p["TIPUS_TRAM"],
                    "lines": lines,
                    "conflict": bool(
                        uid in self.changed
                        or p["incidencias"]
                        or season_mismatch(p)
                        or other_reservations(p, evidence)
                    ),
                    "work": "work_intersection" in evidence.get("flags", []),
                }
            )
        self.lots = {}
        lots = []
        for lot in free_records(self.sources, self.checks.get("lots")):
            if not lot["area"] or not lot["address"]:
                continue
            uid = "L-" + lot["id"]
            self.lots[uid] = lot
            lots.append(
                {
                    "id": uid,
                    "area": lot["area"],
                    "address": lot["address"],
                    "zone": "L",
                    "lines": [[screen(*xy) for xy in line] for line in lot["lines"]],
                    "work": bool(lot["works"]),
                    "conflict": assessment.lot_caution(lot),
                }
            )
        self.parks, parking, meta_parks = catalog(parking_dir)
        self.parking_version = parking["version"]
        self.map_data = {
            "areas": neighborhoods(),
            "parking_version": self.parking_version,
            "parking_source": meta_parks,
            "budget_sources": {"city": CITY, "ceiling": LIMIT, "reviewed": REFERENCE["reviewed"]},
            "parking_counts": parking["metrics"],
            "parks": [
                {
                    "id": s["id"],
                    "name": s["name"],
                    "area": s["area"],
                    "address": s["address"],
                    "coords": s["coords"],
                    "zone": "P",
                    "rotation": s["rotation"],
                }
                for s in self.parks.values()
            ],
            "version": self.version,
            "origin": ORIGIN,
            "scale": SCALE,
            "segments": segments,
            "lots": lots,
            "roads": roads,
            "blocks": blocks,
            "attribution": layer["attribution"],
            "graph": meta,
            "period": self.sources["B01"]["period"],
            "observed": self.sources["B08"]["reference"],
            "street_date": self.street_date,
        }
        self.compressed = pack(self.map_data)

    def schedules(self, uid, start, end):
        props = self.addresses[uid]
        schedules = []

        def record(key, code, text):
            meta = self.sources[key]
            schedules.append(
                {
                    "source": key,
                    "id": code,
                    "text": text,
                    "reference": meta["reference"],
                    "windows": observed_windows(text, start, end),
                }
            )

        record("B02", props["ID_HORARIO"], props["horario"])
        if props["horario1"] and props["horario1"] != props["horario"]:
            record("B02", props["ID_HORARIO1"], props["horario1"])
        for issue in self.cases.get(uid, []):
            if issue["issue"] == "dum_text":
                other = issue["right"]
                record("B08", other["record_id"], other["value"])
        return schedules

    def review_context(self, ledger, ids):
        """Include shared schedules and dates still under review after a gap."""
        missing = {}
        dates = self.calendar_conflicts.copy()
        for target, case, category in ledger.missing_checks():
            if category == "holiday_calendar":
                dates.add(target.removeprefix("FEST-"))
            else:
                missing.setdefault(target, []).append(case)
        if not missing:
            return self.changed, dates
        changed = {}
        for uid in ids:
            cases = set(self.changed.get(uid, ()))
            for key, ref in current.references(self.addresses.get(uid, {})):
                cases.update(missing.get(current.target(key, ref), ()))
            if cases:
                changed[uid] = tuple(sorted(cases))
        return changed, dates

    @staticmethod
    def calendar_holds(start, end, conflicts):
        last = (end.astimezone(UTC) - timedelta(minutes=1)).astimezone(ZONE)
        return tuple(
            f"BCN:FEST-{day}:holiday_calendar"
            for day in sorted(conflicts)
            if start.date().isoformat() <= day <= last.date().isoformat()
        )

    def preview(self, ledger, body):
        """Only describe schedule overlaps. Even a negative match cannot imply permission."""
        if body.get("version") != self.version or ledger.latest()["version"] != self.version:
            raise ValueError("stale")
        ids = body["ids"].split(",")
        if len(ids) > 60:
            raise ValueError("ids")
        profile, start, end = params(body)
        paused = ledger.paused()
        alerts = ledger.alerts(ids)
        changed, dates = self.review_context(ledger, ids)
        calendar = bool(self.calendar_holds(start, end, dates))
        result = {}
        for uid in ids:
            props = self.addresses.get(uid)
            if not props or props["barrio"] in paused:
                continue
            entries = self.schedules(uid, start, end)
            state = window_state(entries)
            if uid in changed or calendar or vh_conflict(props, start, end):
                state = "conflict"
            result[uid] = {
                "state": state,
                "needs_loading": props["TIPUS_TRAM"] == "DUM"
                and not (profile.vehicle == "goods" and profile.authorized and profile.loading),
            }
            if uid in alerts:
                result[uid]["alert"] = True
        return result

    def compare(self, ledger, body, detail=False):
        if body.get("version") != self.version or ledger.latest()["version"] != self.version:
            raise ValueError("stale")
        cut = ledger.latest(True)
        if (
            body.get("parking_version") != self.parking_version
            or not cut
            or cut["version"] != self.parking_version
        ):
            raise ValueError("stale")
        ids = body["ids"].split(",")
        if not 1 <= len(ids) <= (1 if detail else 180) or any(
            not re.fullmatch(r"(?:[PL]-)?[0-9]{1,14}", i) for i in ids
        ):
            raise ValueError("ids")
        height = body.get("height", "")
        if height and (not re.fullmatch("[1-4][0-9]{2}", height)):
            raise ValueError("height")
        profile, start, end = params(body)
        now = ledger.clock()
        book = evidence.current(today=now.astimezone(ZONE).date())
        changed, dates = self.review_context(ledger, ids)
        calendar = bool(self.calendar_holds(start, end, dates))
        if book and dates:
            book = book | {"calendar_conflicts": dates}
        panels = self.checks.get("signs")
        checked = off_hours.checked_inventory(self.sources, self.street_date, book, panels)
        recent = checked and off_hours.recent(self.sources, self.checks, now)
        paused = ledger.paused()
        alerts = ledger.alerts(ids)
        result = {}
        for uid in ids:
            if uid in self.lots:
                lot = self.lots[uid]
                if lot["area"] in paused:
                    continue
                entry = assessment.lot_entry(lot, start, end, book, detail)
            elif uid in self.parks:
                park = self.parks[uid]
                if park["area"] in paused:
                    continue
                if calendar or end.date().isoformat() in dates:
                    park = park | {"alert": True}
                entry = garage_price(
                    park,
                    profile,
                    start,
                    end,
                    int(height) if height else None,
                    uid in alerts,
                    calendar_conflicts=dates,
                )
                assessment.garage(entry)
                budget = garage_budget(park, entry, start, end)
                if budget:
                    entry["budget"] = budget
                if detail:
                    entry["park"] = park
            else:
                props = self.addresses.get(uid)
                if not props or props["barrio"] in paused:
                    continue
                schedules = self.schedules(uid, start, end)
                state = window_state(schedules)
                zone = props["TIPUS_TRAM"]
                work = "work_intersection" in self.evidence.get(uid, {}).get("flags", [])
                vh = vh_conflict(props, start, end)
                env = self.evidence.get(uid, {})
                suspects = list(other_reservations(props, env))
                if reservation_conflict(props, env):
                    suspects.append(aligned_dum(env))
                reservation = bool(suspects)
                entry = assessment.assess(
                    props,
                    schedules,
                    profile,
                    start,
                    end,
                    blocked=uid in alerts or work or reservation or uid in changed or calendar,
                    book=book,
                    detail=detail,
                    reservation=suspects,
                    area_context=(env, self.sources if checked else None, panels, recent)
                    if body["profile"] == "visitor"
                    else None,
                )
                if detail and self.checks and entry.get("source") == "OF312":
                    entry["area_checked"] = self.street_date
                if self.checks and self.checks.get("fiscal", {}).get("status") != "match":
                    for field in ("area_check", "rate_check"):
                        if entry.get(field) == "inventory":
                            entry[field] = "fiscal"
                if reservation and detail:
                    records = " · ".join(
                        f"{r['id']} · {r['category']} · {r['schedule'] or '—'}" for r in suspects
                    )
                    entry["evidence"].insert(
                        0,
                        {
                            "id": "reserveB07",
                            "source": "B07",
                            "url": self.sources["B07"]["url"],
                            "name": "Ajuntament de Barcelona · B07",
                            "locator": records,
                            "reviewed": self.street_date,
                            "es": "Una reserva próxima indica otro uso, horario o excepción. Falta confirmar la acera.",
                            "ca": "Una reserva pròxima indica un altre ús, horari o excepció. Falta confirmar la vorera.",
                        },
                    )
                if vh or reservation or uid in changed or calendar:
                    state = "conflict"
                elif state == "outside" and entry["timing"]["state"] == "unknown":
                    state = "unreadable"
                if detail and (mixed := mixed_context(props, self.sources)):
                    entry["evidence"].insert(
                        0,
                        mixed
                        | {
                            "name": "Ajuntament de Barcelona · B04",
                            "locator": mixed["id"],
                            "reviewed": self.street_date,
                        },
                    )
                if detail and season_mismatch(props, start.date()):
                    entry["season"] = SOURCES["BCN41187"]
                needs = zone == "DUM" and not (
                    profile.vehicle == "goods" and profile.authorized and profile.loading
                )
                if state == "conflict" and needs:
                    entry["group"] = "excluded"
                entry.update(state=state, needs_loading=needs)
            if uid in alerts and not ledger.read_only:
                entry["alerts"] = alerts[uid]
            if detail:
                entry.update(
                    end=end.isoformat(),
                    access_notice=assessment.access_notice(profile, start, end, book),
                    version=self.parking_version if uid in self.parks else self.version,
                )
            result[uid] = entry
        return result

    def stay(self, ledger, body, actor=""):
        if body.get("version") != self.version or ledger.latest()["version"] != self.version:
            raise ValueError("stale")
        uid = body["segment"]
        profile, start, end = params(body)
        props = self.addresses.get(uid)
        holds = ledger.holds(uid, self.version)
        if "REVIEW_VERSION_MISMATCH" in holds:
            raise ValueError("stale")
        changed, dates = self.review_context(ledger, [uid])
        holds = tuple(
            dict.fromkeys((*holds, *changed.get(uid, ()), *self.calendar_holds(start, end, dates)))
        )
        covered = bool(props and "AREA_PAUSED" not in holds)
        env = self.evidence.get(uid, {})
        candidate = Segment(
            uid,
            self.version,
            covered=covered,
            review_holds=holds,
            nearby_works=bool(env.get("works")),
        )
        result = {
            **asdict(evaluate(candidate, profile, start, end)),
            "synthetic": False,
            "paused": "AREA_PAUSED" in holds,
        }
        if not covered:
            return result
        issues = self.cases.get(uid, [])
        schedules = self.schedules(uid, start, end)
        plan = (
            self.compare(
                ledger, body | {"ids": uid, "parking_version": self.parking_version}, detail=True
            )[uid]
            if ledger.latest(True)
            else None
        )
        tasks = (
            []
            if ledger.read_only
            else [t for t in Community(ledger).tasks(actor, uid) if t["segment"] == uid]
        )
        return {
            **result,
            "plan": plan,
            "issues": issues,
            "schedules": schedules,
            "sources": self.sources,
            "tasks": tasks,
            "profile": body["profile"],
            "authorized": profile.authorized,
            "capacity": props["PLACES"],
            "tariff": props["tarifa"],
            "review": bool(holds),
            "alerts": [] if ledger.read_only else ledger.alerts([uid]).get(uid, []),
            "environment": {
                key: [
                    {k: v for k, v in row.items() if k != "preview"} for row in env.get(key, [])[:8]
                ]
                for key in ("works", "reservations", "posts")
            },
        }

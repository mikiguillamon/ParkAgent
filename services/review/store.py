"""Persistent local workflow. A disposition is not an edit to a parking rule."""

import json
import sqlite3
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from services.ingestion.area import review_prices
from services.ingestion.curbs import review_curbs
from services.ingestion.fetch import ROOT, digest

from .schedules import compare

DEFAULT_DB = ROOT / "Data/review/barcelona.sqlite3"
# Older ledgers did not pin the street layer. Only the exact public seed can
# supply that otherwise missing association, never a later local download.
SEED_AREA = "ebde9be677567a37dd01d528d75da4e88be0cc05c0d9f660c38ab44dd1919cd3"
SEED_STREET = "7cb70c0ec899f0d8cf3b1c8d925c166608d34a5a12233d3b1d156bc415aaa7dc"
REASONS = {"left", "right", "format", "absent", "uncertain", "verified", "discarded"}
PRIORITY = {
    "norm_conflict": 1,
    "norm_due": 0,
    "holiday_calendar": 0,
    "fiscal_document": 0,
    "area_csv": 0,
    "area_zip": 0,
    "norm_change": 0,
    "norm_integrity": 0,
    "free_source": 0,
    "area_sign_source": 0,
    "area_map": 3,
    "area_map_hours": 1,
    "free_timed": 1,
    "free_reserved": 1,
    "free_work": 1,
    "ev_coverage": 3,
    "blue_hours_only": 1,
    "reservation_overlap": 1,
    "dum_tariff": 1,
    "dum_text": 1,
    "dum_hours_only": 1,
    "malformed_time": 2,
    "dum_capacity": 3,
    "color_mismatch": 4,
}


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def snapshot(base):
    raw = [
        (base / name).read_bytes()
        for name in ("discrepancias.json", "tramos.geojson", "metricas.json")
    ]
    trace, layer, summary = map(json.loads, raw)
    version = trace["version"]
    if version != layer["version"] or version != summary["version"]:
        raise ValueError("El corte mezcla versiones")
    meta = trace["sources"]["B08"]
    observed = date.fromisoformat(meta["reference"])
    retrieved = datetime.fromisoformat(meta["retrieved_at"])
    if retrieved.utcoffset() is None:
        raise ValueError("Descarga sin zona horaria")
    locations = {}
    expected = {}
    for feature in layer["features"]:
        p = feature["properties"]
        seg = p["ID_TRAM"]
        if not seg or seg in locations:
            raise ValueError("Tramo ausente o repetido")
        locations[seg] = (
            p.get("ADREÇA"),
            p["barrio"],
            digest(encode(feature["geometry"]).encode()),
        )
        if p["incidencias"]:
            expected[seg] = sorted(p["incidencias"].split(", "))
    if not locations or len(locations) != summary["history"][-1]["ids"]:
        raise ValueError("Faltan tramos en el corte")
    actual = {}
    orphans = set()
    for seg, items in trace["cases"].items():
        flags = sorted(item["issue"] for item in items)
        if seg.startswith("DUM-") and flags == ["only_in_b08"]:
            orphans.add(seg)
            continue
        actual[seg] = flags
    if (
        orphans != {f"DUM-{code}" for code in trace.get("only_in_b08", [])}
        or actual != expected
        or Counter(flag for flags in actual.values() for flag in flags) != summary["issues_by_id"]
    ):
        raise ValueError("El corte de incidencias está incompleto")
    review_prices(trace, layer["features"])
    review_curbs(trace, layer["features"], base)
    trace["_properties"] = {f["properties"]["ID_TRAM"]: f["properties"] for f in layer["features"]}
    return (
        trace,
        locations,
        (observed.isoformat(), retrieved.astimezone(UTC).isoformat()),
        digest(b"\0".join(raw)),
    )


def material(issue, sources, location):
    # Repackaging or a new observation day alone must not undo human work.
    values = [location]
    for side in (issue["left"], issue["right"], *issue.get("context", [])):
        if side:
            source = sources[side["source"]]
            values.append([side, source.get("url"), source.get("effective_at")])
    return digest(encode(values).encode())


class Ledger:
    def __init__(self, path=DEFAULT_DB, clock=None, *, read_only=False):
        path = Path(path)
        self.read_only = read_only
        if read_only:
            self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(path)
            self.db.executescript(Path(__file__).with_name("schema.sql").read_text())
        self.db.row_factory = sqlite3.Row
        self.clock = clock or (lambda: datetime.now(UTC))

    def close(self):
        self.db.close()

    def now(self):
        return self.clock().astimezone(UTC).isoformat()

    def latest(self, parking=False):
        return self.db.execute(
            """SELECT version,observed,retrieved FROM snapshots
            WHERE version NOT LIKE 'M-%' AND (version LIKE 'P-%')=? ORDER BY rowid DESC LIMIT 1""",
            (parking,),
        ).fetchone()

    def _case(self, key):
        row = self.db.execute("SELECT * FROM cases WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("Expediente desconocido")
        return row

    def _event(self, key, actor, action, reason="", version=None):
        if version is None and key.startswith("BCN:NORM-"):
            version = self.db.execute(
                "SELECT version FROM snapshots WHERE version LIKE 'M-%' ORDER BY rowid DESC LIMIT 1"
            ).fetchone()["version"]
        if version is None:
            version = self.latest(key.startswith("BCN:P-"))["version"]
        self.db.execute(
            """INSERT INTO events(id,generation,at,actor,action,reason,version)
              SELECT id,generation,?,?,?,?,? FROM cases WHERE id=?""",
            (self.now(), actor, action, reason, version, key),
        )

    def _transition(
        self, key, state, actor, action, reason="", due=None, restart=False, version=None
    ):
        self.db.execute(
            """UPDATE cases SET state=?,updated=?,due=?,revision=revision+1,
                 generation=generation+? WHERE id=?""",
            (state, self.now(), due, int(restart), key),
        )
        self._event(key, actor, action, reason, version)

    def sync(self, base, *, paired_parking=None):
        trace, locations, dates, checksum = snapshot(base)
        if any(
            s.startswith(("P-", "NORM-")) for s in locations.keys() | trace["cases"].keys()
        ) or trace["version"].startswith(("P-", "M-")):
            raise ValueError("Espacio de identificadores reservado")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._sync(trace, locations, dates, checksum, False)
            if paired_parking is not None:
                self._parking(paired_parking)
                if (
                    self.latest(True)["version"] != paired_parking["version"]
                    or self.latest()["version"] != trace["version"]
                ):
                    raise ValueError("No se puede reactivar un corte anterior")

    def sync_parking(self, trace):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._parking(trace)

    def _parking(self, trace):
        if (
            not trace["version"].startswith("P-")
            or not trace["locations"]
            or not all(k.startswith("P-") for k in trace["locations"])
            or not trace["cases"].keys() <= trace["locations"].keys()
        ):
            raise ValueError("Corte de parkings incompleto")
        dates = (
            date.fromisoformat(trace["observed"]).isoformat(),
            datetime.fromisoformat(trace["retrieved"]).astimezone(UTC).isoformat(),
        )
        self._sync(trace, trace["locations"], dates, digest(encode(trace).encode()), True)

    def _sync(self, trace, locations, dates, checksum, parking):
        version = trace["version"]
        known = self.db.execute(
            "SELECT digest,sources FROM snapshots WHERE version=?", (version,)
        ).fetchone()
        if known:
            if known["digest"] != checksum:
                raise ValueError("El contenido de esta versión ha cambiado")
            sources = json.loads(known["sources"])
            previous = sources.get("B07", {}).get("context_sha256")
            current = trace["sources"].get("B07", {}).get("context_sha256")
            if previous and previous != current:
                raise ValueError("La capa de reservas de esta versión ha cambiado")
            if not parking and self.latest()["version"] == version:
                if current and not previous and checksum == SEED_AREA and current != SEED_STREET:
                    raise ValueError("La capa de señales no coincide con la semilla")
                categories = {"area_map", "area_map_hours"}
                if previous or (checksum == SEED_AREA and current == SEED_STREET):
                    categories.add("area_sign")
                self._add_detectors(trace, locations, sources, categories)
            return
        last = self.latest(parking)
        if last and (dates[0] < last["observed"] or dates[1] <= last["retrieved"]):
            raise ValueError("El corte es anterior al último importado")
        self.db.execute(
            "INSERT INTO snapshots VALUES (?,?,?,?,?,?)",
            (version, *dates, self.now(), encode(trace["sources"]), checksum),
        )
        self.db.execute("DELETE FROM segments WHERE (segment LIKE 'P-%')=?", (parking,))
        self.db.executemany(
            "INSERT INTO segments VALUES (?,?,?,?)", ((k, *v) for k, v in locations.items())
        )
        for report in self.db.execute(
            "SELECT * FROM cases WHERE category LIKE 'report:%' AND (segment LIKE 'P-%')=?",
            (parking,),
        ).fetchall():
            loc = locations.get(report["segment"])
            if not loc and report["present"]:
                self.db.execute("UPDATE cases SET present=0 WHERE id=?", (report["id"],))
                self._transition(
                    report["id"], "checking", "import", "absent", restart=True, version=version
                )
            elif loc and (
                not report["present"]
                or loc != (report["address"], report["area"], report["fingerprint"])
            ):
                self.db.execute(
                    "UPDATE cases SET address=?,area=?,fingerprint=?,present=1 WHERE id=?",
                    (*loc, report["id"]),
                )
                self._transition(
                    report["id"], "checking", "import", "changed", restart=True, version=version
                )
        seen = set()
        for seg, items in trace["cases"].items():
            loc = locations.get(seg) or trace.get("_curbs", {}).get(seg, (None, None, None))
            for issue in items:
                key = f"BCN:{seg}:{issue['issue']}"
                seen.add(key)
                self._observe(key, seg, issue, loc, trace)
        if not parking:
            from .signs import advance as advance_signs

            advance_signs(self, trace, locations, seen)
        active = self.db.execute(
            """SELECT id FROM cases WHERE present=1 AND category NOT LIKE 'report:%'
            AND segment NOT LIKE 'NORM-%' AND (segment LIKE 'P-%')=?""",
            (parking,),
        ).fetchall()
        for row in active:
            key = row["id"]
            if key not in seen:
                self.db.execute("UPDATE cases SET present=0 WHERE id=?", (key,))
                self._transition(key, "checking", "import", "absent", version=version)

    def _add_detectors(self, trace, locations, sources, categories):
        """Only append new detector cases to the latest byte-identical import."""
        existing = {
            tuple(r)
            for r in self.db.execute(
                "SELECT segment,category FROM cases WHERE category IN ('area_sign','area_map','area_map_hours')"
            )
        }
        for seg, items in trace["cases"].items():
            for item in items:
                category = item["issue"]
                if category not in categories or (seg, category) in existing:
                    continue
                # Preserve all previously recorded sources, observations and
                # decisions. The new comparison owns any missing source cards.
                sides = (item["left"], item["right"], *item.get("context", []))
                extra = {
                    s["source"]: trace["sources"][s["source"]]
                    for s in sides
                    if s and s["source"] not in sources
                }
                issue = item | {"supplement": extra}
                if category == "area_sign":
                    issue["context_sha256"] = trace["sources"]["B07"]["context_sha256"]
                self._observe(f"BCN:{seg}:{category}", seg, issue, locations[seg], trace)

    def _observe(self, key, seg, issue, loc, trace, *, actor="import"):
        version = trace["version"]
        fingerprint = material(issue, trace["sources"], loc)
        question = (
            compare(issue["left"]["value"], issue["right"]["value"])
            if issue["issue"] == "dum_text"
            else None
        )
        old = self.db.execute("SELECT * FROM cases WHERE id=?", (key,)).fetchone()
        if not old:
            self.db.execute(
                """INSERT INTO cases(id,segment,address,area,category,label,state,present,
            fingerprint,question,created,updated) VALUES (?,?,?,?,?,?,'open',1,?,?,?,?)""",
                (
                    key,
                    seg,
                    *loc[:2],
                    issue["issue"],
                    issue["field"],
                    fingerprint,
                    encode(question),
                    self.now(),
                    self.now(),
                ),
            )
            self._event(key, actor, "opened", version=version)
        elif not old["present"] or old["fingerprint"] != fingerprint:
            self.db.execute(
                """UPDATE cases SET present=1,address=?,area=?,fingerprint=?,question=?,label=? WHERE id=?""",
                (*loc[:2], fingerprint, encode(question), issue["field"], key),
            )
            self._transition(
                key,
                "open",
                actor,
                "changed" if old["present"] else "returned",
                restart=True,
                version=version,
            )
        elif actor == "field":
            # Retrying the identical field form is idempotent.
            return
        else:
            self.db.execute("UPDATE cases SET revision=revision+1 WHERE id=?", (key,))
        if issue["issue"].startswith("sign:"):
            self.db.execute(
                "INSERT INTO field_evidence VALUES (?,?,?,?,?,?,?,?)",
                (
                    key,
                    version,
                    self._case(key)["generation"],
                    encode(issue),
                    encode(loc),
                    self.now(),
                    issue["note"]["date"],
                    int(issue["comparison"] != "same_hours"),
                ),
            )
            return
        self.db.execute(
            "INSERT INTO evidence VALUES (?,?,?,?,?)",
            (key, version, self._case(key)["generation"], encode(issue), encode(loc)),
        )

    def expire(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute(
                "DELETE FROM attempts WHERE at<=?",
                ((self.clock() - timedelta(days=1)).isoformat(),),
            )
            now = self.now()
            expired = self.db.execute(
                "SELECT id,generation FROM observations WHERE expires<=?", (now,)
            ).fetchall()
            self.db.execute("DELETE FROM observations WHERE expires<=?", (now,))
            for obs in expired:
                self.removed(obs, "expired")
            for row in self.db.execute(
                "SELECT * FROM cases WHERE due<=?", (self.now(),)
            ).fetchall():
                archived = row["state"] == "archived"
                self._transition(
                    row["id"],
                    "open" if archived else "checking",
                    "clock",
                    "review_due" if archived else "request_expired",
                    restart=archived,
                )

    def moderate(self, key, revision, action, reason=""):
        self.expire()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self._case(key)
            if revision != row["revision"]:
                raise ValueError("El caso cambió. Actualiza la ficha.")
            state = row["state"]
            if action == "take" and state in ("open", "field"):
                self._transition(key, "checking", "desk", action)
            elif action == "request" and state in ("open", "checking") and self.can_ask(row):
                due = (self.clock() + timedelta(days=7)).isoformat()
                self._transition(key, "field", "desk", action, due=due)
            elif action == "archive" and state == "checking" and reason in REASONS:
                if reason in ("left", "right") and (
                    not row["present"] or not self._has_value(key, reason)
                ):
                    raise ValueError("Falta la evidencia seleccionada")
                days = 1 if row["category"] == "report:temporary" else 30
                self._transition(
                    key,
                    "archived",
                    "desk",
                    action,
                    reason,
                    (self.clock() + timedelta(days=days)).isoformat(),
                )
            elif action == "reopen" and state == "archived":
                self._transition(key, "open", "desk", action)
            else:
                raise ValueError("Acción o motivo no válido en este estado")

    def _has_value(self, key, side):
        table = "field_evidence" if ":sign:" in key else "evidence"
        last = self.db.execute(
            f"SELECT issue FROM {table} WHERE id=? ORDER BY rowid DESC LIMIT 1", (key,)
        ).fetchone()
        return last is not None and (json.loads(last["issue"])[side] or {}).get("value") is not None

    def removed(self, obs, action):
        row = self._case(obs["id"])
        if row["generation"] == obs["generation"]:
            self._transition(row["id"], "checking", "community", action)
        else:
            self.db.execute(
                "INSERT INTO events(id,generation,at,actor,action,reason) VALUES(?,?,?,'community',?,'')",
                (obs["id"], obs["generation"], self.now(), action),
            )

    def observations(self, row):
        return [
            dict(o)
            for o in self.db.execute(
                """SELECT observed,expires,side,answer,hours,version
            FROM observations WHERE id=? AND generation=? ORDER BY observed""",
                (row["id"], row["generation"]),
            )
        ]

    def signal(self, row):
        observations = self.observations(row)
        if len(observations) < 2:
            return "single" if observations else "none"
        sides = {o["side"] for o in observations}
        if len(sides) > 1 or "unknown" in sides:
            return "different_sides"
        values = {(o["answer"], o["hours"]) for o in observations}
        if any(o["answer"] == "unclear" for o in observations):
            return "unclear"
        return "agreement" if len(values) == 1 else "conflict"

    def can_ask(self, row):
        return bool(
            row["present"]
            and row["area"]
            and row["address"]
            and row["question"]
            and (json.loads(row["question"]) or {}).get("day")
            and len(self.observations(row)) < 2
        )

    def _summary(self, row):
        data = dict(row)
        data["signal"] = self.signal(row)
        data["can_ask"] = row["state"] != "archived" and self.can_ask(row)
        data["question"] = json.loads(row["question"] or "null")
        data["priority"] = PRIORITY.get(row["category"], 2)
        if row["category"].startswith("report:"):
            data["priority"] = 0
        if data["question"] and data["question"]["kind"] == "format":
            data["priority"] = 3
        return data

    def queue(self):
        self.expire()
        cases = [self._summary(r) for r in self.db.execute("SELECT * FROM cases")]
        return sorted(
            cases,
            key=lambda c: (
                c["state"] == "archived",
                c["priority"],
                -(c["question"] or {}).get("minutes_per_week", 0),
                c["updated"],
                c["id"],
            ),
        )

    def detail(self, key):
        self.expire()
        data = self._summary(self._case(key))
        data["observations"] = self.observations(data)
        data["events"] = [
            dict(r)
            for r in self.db.execute("SELECT * FROM events WHERE id=? ORDER BY seq DESC", (key,))
        ]
        data["history"] = []
        table = "field_evidence" if ":sign:" in key else "evidence"
        for item in self.db.execute(
            f"""SELECT e.*,s.sources,s.recorded,s.observed FROM {table} e
              JOIN snapshots s ON s.version=e.version WHERE id=? ORDER BY e.rowid DESC""",
            (key,),
        ):
            issue = json.loads(item["issue"])
            sources = json.loads(item["sources"])
            if table == "field_evidence":
                sources["FIELD"] = issue["field_source"]
            if issue["issue"] in ("area_sign", "area_map", "area_map_hours"):
                sources = issue.get("supplement", {}) | sources
            sides = (issue["left"], issue["right"], *issue.get("context", []))
            used = {s["source"]: sources[s["source"]] for s in sides if s}
            data["history"].append(
                {
                    **dict(item),
                    "issue": issue,
                    "sources": used,
                    "location": json.loads(item["location"]),
                }
            )
        return data

    def holds(self, segment, version):
        """Read-only safety input. Closing an investigation never approves a rule."""
        if not self.read_only:
            self.expire()
        if not self.latest() or self.latest()["version"] != version:
            return ("REVIEW_VERSION_MISMATCH",)
        place = self.db.execute("SELECT area FROM segments WHERE segment=?", (segment,)).fetchone()
        if place and place["area"] in self.paused():
            return ("AREA_PAUSED",)
        return tuple(
            r["id"]
            for r in self.db.execute(
                """
          SELECT id FROM cases c WHERE segment=? AND (
            (category NOT LIKE 'report:%' AND category NOT IN ('color_mismatch','dum_capacity','area_map')
             AND NOT coalesce((SELECT json_extract(e.issue,'$.informational') FROM evidence e
                 WHERE e.id=c.id ORDER BY e.rowid DESC LIMIT 1),0))
            OR EXISTS (SELECT 1 FROM observations o WHERE o.id=c.id AND o.generation=c.generation)
          ) ORDER BY id""",
                (segment,),
            )
        )

    def missing_checks(self):
        """A missing comparison cannot clear a prior material conflict."""
        return self.db.execute(
            """SELECT segment, id, category FROM cases c
               WHERE present=0 AND category IN ('area_csv','area_zip','holiday_calendar')
               AND NOT coalesce((SELECT json_extract(e.issue,'$.informational') FROM evidence e
                    WHERE e.id=c.id ORDER BY e.rowid DESC LIMIT 1),0)"""
        )

    def alerts(self, segments):
        """Only show the category and local day, never a participant or an answer to a check."""
        if not segments:
            return {}
        marks = ",".join("?" for _ in segments)
        rows = self.db.execute(
            f"""
            SELECT c.segment, o.answer, MAX(o.observed) AS latest
            FROM observations o JOIN cases c ON c.id=o.id AND c.generation=o.generation
            WHERE o.expires>? AND c.segment IN ({marks})
            AND (c.category LIKE 'report:%' OR o.answer IN ('temporary','missing'))
            GROUP BY c.segment, o.answer ORDER BY latest DESC
        """,
            (self.now(), *segments),
        )
        alerts = {}
        for row in rows:
            local = datetime.fromisoformat(row["latest"]).astimezone(ZoneInfo("Europe/Madrid"))
            alerts.setdefault(row["segment"], []).append(
                {"kind": row["answer"], "date": local.date().isoformat()}
            )
        if not self.read_only:
            # A later matching observation or an archived case cannot validate an earlier
            # conflict. The public deployment never receives local field evidence.
            for record in self.db.execute(
                f"""SELECT c.segment, MAX(f.day) AS day FROM field_evidence f
                JOIN cases c ON c.id=f.id WHERE f.hold=1 AND c.segment IN ({marks})
                GROUP BY c.segment""",
                segments,
            ):
                alerts.setdefault(record["segment"], []).append(
                    {"kind": "sign", "date": record["day"]}
                )
        return alerts

    def paused(self):
        return [
            r[0]
            for r in self.db.execute("""SELECT area FROM area_events WHERE enabled=0
               AND seq IN (SELECT MAX(seq) FROM area_events GROUP BY area) ORDER BY area""")
        ]

    def set_area(self, area, enabled, reason):
        if type(enabled) is not bool or reason not in (
            ("reviewed",) if enabled else ("coverage", "incident", "obsolete")
        ):
            raise ValueError("Indica un motivo válido")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if not self.db.execute("SELECT 1 FROM segments WHERE area=?", (area,)).fetchone():
                raise ValueError("Barrio desconocido")
            if enabled != (area in self.paused()):
                raise ValueError("La zona ya tiene este estado")
            self.db.execute(
                "INSERT INTO area_events(area,enabled,at,reason,version) VALUES(?,?,?,?,?)",
                (area, enabled, self.now(), reason, self.latest()["version"]),
            )

    def operations(self):
        return {
            "paused": self.paused(),
            "areas": [
                dict(r)
                for r in self.db.execute(
                    "SELECT area, SUM(segment NOT LIKE 'P-%') AS count, SUM(segment LIKE 'P-%') AS parks FROM segments WHERE area IS NOT NULL GROUP BY area ORDER BY area"
                )
            ],
            "imports": [
                dict(r)
                for r in self.db.execute(
                    """SELECT version,observed,retrieved,recorded,digest FROM snapshots
                    WHERE version NOT LIKE 'P-%' AND version NOT LIKE 'M-%' ORDER BY rowid DESC LIMIT 50"""
                )
            ],
            "history": [
                dict(r)
                for r in self.db.execute("SELECT * FROM area_events ORDER BY seq DESC LIMIT 50")
            ],
        }

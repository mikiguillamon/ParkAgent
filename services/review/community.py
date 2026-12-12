"""Opt-in, on-site checks. No outbound delivery, coordinates, free text or photographs."""

import json
import re
import secrets
import unicodedata
from datetime import timedelta

from .schedules import CLOCK
from .store import encode

KINDS = {
    "temporary": "Restricción temporal",
    "missing": "Falta la señal",
    "tariff": "Tarifa distinta",
    "side": "Lado incorrecto",
    "schedule": "Horario distinto",
    "space": "Plaza inexistente",
}


def normalize(value):
    return "".join(
        c for c in unicodedata.normalize("NFD", value.lower()) if not unicodedata.combining(c)
    )


def validate(body, keys):
    if set(body) != keys or body["stationary"] is not True:
        raise ValueError("Confirma que estás a pie o con el vehículo estacionado.")
    if body["side"] not in ("odd", "even", "unknown"):
        raise ValueError("Indica el lado observado.")


def validate_hours(answer, hours):
    if (
        answer not in ("hours", "absent", "missing", "unclear", "temporary")
        or type(hours) is not list
    ):
        raise ValueError("Respuesta no reconocida")
    if (answer == "hours" and len(hours) not in (2, 4)) or (answer != "hours" and hours):
        raise ValueError("Indica una o dos franjas completas")
    if any(not isinstance(h, str) or not re.fullmatch(CLOCK, h) for h in hours) or (
        hours and (sorted(hours) != hours or len(set(hours)) != len(hours))
    ):
        raise ValueError("Comprueba las horas y su orden")


class Community:
    def __init__(self, ledger):
        self.ledger = ledger
        self.db = ledger.db
        self.db.create_function("fold", 1, normalize)

    def places(self, query):
        q = normalize(query.strip())
        if len(q) < 2 and not q.isdecimal():
            return []
        rows = self.db.execute(
            """SELECT address,area,segment FROM segments WHERE address IS NOT NULL AND
                (segment=? OR instr(fold(address),?)>0) ORDER BY segment=? DESC, address LIMIT 20""",
            (q.upper(), q, q.upper()),
        )
        return [dict(row) for row in rows]

    def tasks(self, actor, query):
        self.ledger.expire()
        q = normalize(query.strip())
        if len(q) < 2 and not q.isdecimal():
            return []
        rows = self.db.execute(
            """SELECT c.id,c.segment,c.address,c.area,c.question,c.generation
             FROM cases c WHERE c.state='field' AND c.present AND
             (c.segment=? OR instr(fold(c.address),?)>0 OR instr(fold(c.area),?)>0)
             AND NOT EXISTS (SELECT 1 FROM observations o WHERE o.id=c.id AND
                          o.generation=c.generation AND o.participant=?)
             ORDER BY c.segment=? DESC,c.due LIMIT 10""",
            (q, q, q, actor, q),
        )
        return [
            {k: r[k] for k in ("id", "segment", "address", "area", "generation")}
            | {"day": json.loads(r["question"])["day"]}
            for r in rows
        ]

    def _save(self, actor, row, side, answer, hours):
        n = self.db.execute(
            "SELECT COUNT(*) FROM attempts WHERE participant=?", (actor,)
        ).fetchone()[0]
        if n >= 5:
            raise ValueError("Límite de cinco aportaciones en 24 horas")
        if self.db.execute(
            "SELECT 1 FROM observations WHERE id=? AND generation=? AND participant=?",
            (row["id"], row["generation"], actor),
        ).fetchone():
            raise ValueError("Ya has respondido a esta comprobación")
        token = secrets.token_hex(16)
        now = self.ledger.clock()
        ttl = timedelta(days=1 if answer == "temporary" else 30)
        self.db.execute("INSERT INTO attempts VALUES (?,?)", (actor, now.isoformat()))
        self.db.execute(
            "INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                token,
                row["id"],
                row["generation"],
                actor,
                side,
                answer,
                encode(hours),
                now.isoformat(),
                (now + ttl).isoformat(),
                self.ledger.latest(row["segment"].startswith("P-"))["version"],
            ),
        )
        key = row["id"]
        signal = self.ledger.signal(row)
        if row["state"] == "field" and (signal not in ("none", "single") or answer == "temporary"):
            self.ledger._transition(key, "checking", "community", "received", signal)
        else:
            self.db.execute(
                "UPDATE cases SET updated=?, revision=revision+1 WHERE id=?",
                (self.ledger.now(), key),
            )
            self.ledger._event(key, "community", "received", signal)
        return token

    def answer(self, actor, body):
        validate(body, {"stationary", "side", "id", "generation", "answer", "hours"})
        validate_hours(body["answer"], body["hours"])
        self.ledger.expire()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.ledger._case(body["id"])
            if (
                row["state"] != "field"
                or row["generation"] != body["generation"]
                or not self.ledger.can_ask(row)
            ):
                raise ValueError("La pregunta ha cambiado o ha caducado")
            return self._save(actor, row, body["side"], body["answer"], body["hours"])

    def report(self, actor, body):
        validate(body, {"segment", "kind", "stationary", "side"})
        seg, kind = body["segment"], body["kind"]
        self.ledger.expire()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            loc = self.db.execute("SELECT * FROM segments WHERE segment=?", (seg,)).fetchone()
            if not loc or not loc["address"] or kind not in KINDS:
                raise ValueError("Tramo o aviso desconocido")
            if seg.startswith("P-") and (body["side"] != "unknown" or kind == "side"):
                raise ValueError("Aviso de aparcamiento inválido")
            key = f"BCN:{seg}:report:{kind}"
            result = self.db.execute(
                """INSERT OR IGNORE INTO cases(id,segment,address,area,category,label,
                state,present,fingerprint,created,updated) VALUES(?,?,?,?,?,?,'open',1,?,?,?)""",
                (
                    key,
                    seg,
                    loc["address"],
                    loc["area"],
                    "report:" + kind,
                    KINDS[kind],
                    loc["geometry"],
                    self.ledger.now(),
                    self.ledger.now(),
                ),
            )
            if result.rowcount:
                self.ledger._event(key, "community", "opened")
            elif self.ledger._case(key)["state"] == "archived":
                self.ledger._transition(key, "open", "community", "returned", restart=True)
            return self._save(actor, self.ledger._case(key), body["side"], kind, [])

    def mine(self, actor):
        self.ledger.expire()
        return [
            dict(r)
            for r in self.db.execute(
                """SELECT o.id,o.token,o.observed,o.expires,c.address,
            c.label,c.state,o.answer,o.side,o.hours,o.generation,c.generation AS current_generation
            FROM observations o JOIN cases c ON c.id=o.id WHERE o.participant=? ORDER BY o.observed DESC""",
                (actor,),
            )
        ]

    def withdraw(self, actor, token):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT id,generation FROM observations WHERE token=? AND participant=?",
                (token, actor),
            ).fetchone()
            if not row:
                raise ValueError("Aportación no disponible")
            self.db.execute("DELETE FROM observations WHERE token=?", (token,))
            self.ledger.removed(row, "withdrawn")

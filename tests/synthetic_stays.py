"""Reviewed fictitious streets. Only the test server imports this adapter."""

from dataclasses import asdict, replace

from services.app.planner import City, local_time, pack, params
from services.app.prices import minutes
from services.rules.engine import evaluate
from services.rules.model import Rule, Segment, Status, Use

BEGIN = local_time("2026-12-14T22:00")
CHANGE = local_time("2026-12-15T08:00")
END = local_time("2026-12-15T22:00")
RULES = {
    "99999001": (
        "SIMULACIÓN · Libre hasta las 08 h",
        (
            Rule("demo/free", Use.FREE, BEGIN, CHANGE),
            Rule("demo/bus", Use.BUS, CHANGE, END),
        ),
    ),
    "99999002": (
        "SIMULACIÓN · Tique sin coste",
        (Rule("demo/ticket", Use.PAID, BEGIN, END, hourly_cents=(("C", 0),)),),
    ),
}
ACTIONS = {"obtain_ticket": "ticket", "move": "move", "check": "check"}


def project(result, detail):
    parts = []
    for part in result.intervals:
        step = None
        if part.action:
            step = {
                "at": part.start.isoformat(),
                "kind": ACTIONS[part.action],
                "conditional": part.status in (Status.CONDITIONAL, Status.UNKNOWN),
            }
        parts.append(
            {
                "start": part.start.isoformat(),
                "end": part.end.isoformat(),
                "state": {Status.COMPATIBLE: "outside", Status.UNKNOWN: "unknown"}.get(
                    part.status, "inside"
                ),
                "minutes": minutes(part.start, part.end),
                "cents": part.cents,
                "use": part.status,
                "action": step,
                "reason": step["kind"] if step else "free",
                "evidence": part.evidence,
            }
        )
    timing = {
        "state": "mixed" if len(parts) > 1 else parts[0]["state"],
        "free_hint": False,
        "first": {"at": parts[1]["start"], "kind": "start"} if len(parts) > 1 else None,
    }
    if detail:
        timing["parts"] = parts
    return {
        "synthetic": True,
        "cents": result.estimated_cost_cents,
        "use": result.status,
        "source": "synthetic",
        "condition": parts[-1]["reason"],
        "reason": "reserved",
        "timing": timing,
        "first_action": next((p["action"] for p in parts if p["action"]), None),
        "free_verified": result.free_verified,
        "known_cents": result.known_cents,
        "cost_state": "simulation",
        "group": "excluded" if result.status == Status.PROHIBITED else "check",
        "state": "outside" if result.free_verified else "overlaps",
        "evidence": [],
        "horizon": {"until": CHANGE.isoformat(), "kind": "start"} if result.free_verified else None,
    }


class SyntheticCity(City):
    def __init__(self, *args):
        super().__init__(*args)
        template = next(s for s in self.map_data["segments"] if s["id"] == "19")
        self.examples = {}
        for i, (uid, (label, rules)) in enumerate(RULES.items()):
            self.examples[uid] = Segment(
                uid, "synthetic-v2", rules, scope_confirmed=True, reviewed=True
            )
            self.addresses[uid] = self.addresses["19"] | {
                "ID_TRAM": uid,
                "ADREÇA": label,
                "PLACES": "1",
                "horario": None,
                "horario1": None,
                "tarifa": None,
                "ID_HORARIO": "",
                "ID_TARIFA": "",
            }
            y = 100 + i * 25
            self.map_data["segments"].append(
                template | {"id": uid, "address": label, "lines": [[[1660, y], [1680, y + 20]]]}
            )
        self.compressed = pack(self.map_data)

    def schedules(self, uid, start, end):
        if uid in self.examples:
            return [
                {
                    "source": "synthetic",
                    "id": uid,
                    "text": "SIMULACIÓN",
                    "reference": "2026-12-12",
                    "windows": None,
                }
            ]
        return super().schedules(uid, start, end)

    def decision(self, ledger, uid, body):
        return evaluate(
            replace(self.examples[uid], review_holds=ledger.holds(uid, self.version)), *params(body)
        )

    def compare(self, ledger, body, detail=False):
        result = super().compare(ledger, body, detail)
        for uid in self.examples.keys() & result.keys():
            data = result[uid]
            data.clear()
            _, start, end = params(body)
            data.update(
                project(self.decision(ledger, uid, body), detail),
                minutes=minutes(start, end),
                version=self.version,
                end=end.isoformat(),
            )
        return result

    def stay(self, ledger, body, actor=""):
        data = super().stay(ledger, body, actor)
        uid = body["segment"]
        if uid in self.examples and not data["paused"]:
            data.update(asdict(self.decision(ledger, uid, body)), synthetic=True)
        return data

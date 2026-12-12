"""Local regulatory watch. No network, external notices or rule activation."""

import json
from datetime import date, datetime

from services.app import evidence
from services.ingestion.fetch import digest
from services.ingestion.provenance import record, side

from .store import encode

NOTICE_DAYS = 14


def matrix_source(book):
    return {
        "name": "Expediente normativo",
        "publisher": "ParkAgent",
        "reference": book.get("reviewed"),
        "reference_kind": "Revisión documental",
        "effective_at": None,
        "sha256": book.get("checksum"),
    }


def edition(ledger, raw):
    """Keep the last complete reviewed edition even if a file is replaced or lost."""
    checksum = digest(raw) if raw is not None else None
    recent = ledger.db.execute(
        "SELECT * FROM policy_editions ORDER BY rowid DESC LIMIT 2"
    ).fetchall()
    books = [json.loads(row["content"]) for row in recent]
    if checksum == evidence.PIN:
        try:
            candidate = json.loads(raw)
            release = candidate["version"]
            if (
                candidate["municipality"] != "BCN"
                or not candidate["claims"]
                or not candidate["sources"]
                or date.fromisoformat(candidate["reviewed"])
                >= date.fromisoformat(candidate["review_before"])
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError) as err:
            raise ValueError("Expediente normativo incompleto") from err
        if not recent or recent[0]["digest"] != checksum:
            if ledger.db.execute(
                "SELECT 1 FROM policy_editions WHERE edition=? AND digest!=?", (release, checksum)
            ).fetchone():
                raise ValueError("Edición normativa ya registrada con otras huellas")
            candidate["checksum"] = checksum
            ledger.db.execute(
                "INSERT INTO policy_editions VALUES (?,?,?)", (release, checksum, encode(candidate))
            )
            books.insert(0, candidate)
    current, previous = (books + [{}, {}])[:2]
    return current, previous, checksum


def document(book, key):
    """Compare only source data and related claims, separately from download/packaging."""
    src = book["sources"].get(key)
    if src is None:
        return None
    return {
        "source": {k: v for k, v in src.items() if k != "retrieved_at"},
        "claims": {k: v for k, v in book["claims"].items() if v["source"] == key},
    }


def changes(old, new, registry):
    if not old:
        return
    for key in sorted(old["sources"].keys() | new["sources"].keys()):
        before, after = document(old, key), document(new, key)
        if before == after:
            continue
        sides = []
        for prefix, book, data in [("prev", old, before), ("next", new, after)]:
            label = f"{prefix}-{key}"
            registry[label] = book["sources"].get(key, matrix_source(book))
            value = None
            if data:
                src = data["source"]
                value = f"{src['name']} · {src['status']} · {src.get('license') or 'sin licencia'}"
            sides.append(side(label, key, value) | {"document": data})
        yield key, record("norm_change", f"Cambio documental · {key}", *sides, registry)


def observe(ledger, raw):
    """Commit separately from B01 and B11. A new review date is not a legal expiry."""
    now = ledger.now()
    today = datetime.fromisoformat(now).astimezone(evidence.BCN).date()
    day = today.isoformat()
    with ledger.db:
        ledger.db.execute("BEGIN IMMEDIATE")
        book, previous, checksum = edition(ledger, raw)
        deadline = date.fromisoformat(book["review_before"]) if book else None
        overdue = bool(deadline and today >= deadline)
        upcoming = deadline and 0 < (deadline - today).days <= NOTICE_DAYS
        # Preserve existing snapshot identities outside the notice window. Never
        # fingerprint a daily countdown, which would undo a reviewer's work.
        phase = "upcoming" if upcoming else overdue
        signature = digest(encode([book.get("checksum"), evidence.PIN, checksum, phase]).encode())
        last = ledger.db.execute(
            "SELECT version,digest FROM snapshots WHERE version LIKE 'M-%' ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        if last and last["digest"] == signature:
            return last["version"]
        # The prior snapshot distinguishes a recovery from a duplicate run.
        uid = "M-" + digest(((last["version"] if last else "") + signature).encode())
        sources = {**book.get("sources", {}), "matrix": matrix_source(book)}
        results = []
        if checksum != evidence.PIN:
            sources["local"] = {
                "name": "Archivo local",
                "publisher": "ParkAgent",
                "reference_kind": "Comprobación de integridad",
                "reference": day,
                "sha256": checksum,
                "effective_at": None,
            }
            results.append(
                (
                    "MATRIX",
                    record(
                        "norm_integrity",
                        "Matriz normativa ausente o sin verificar",
                        side("matrix", "pin", evidence.PIN),
                        side("local", "normativa.json", checksum),
                        sources,
                    ),
                )
            )
        if upcoming or overdue:
            label = "Revisión normativa próxima" if upcoming else "Revisión normativa vencida"
            deadline_label = "Revisar antes del " if upcoming else "Plazo de mantenimiento · "
            results.append(
                (
                    "MATRIX",
                    record(
                        "norm_due",
                        label,
                        side("matrix", book["version"], "Revisión del " + book["reviewed"]),
                        side(
                            "matrix",
                            "review_before",
                            deadline_label + book["review_before"],
                        ),
                        sources,
                    ),
                )
            )
        for key, conflict in book.get("conflicts", {}).items():
            pair = [
                side(x["source"], x["id"], x["value"])
                for x in (conflict["left"], conflict["right"])
            ]
            issue = record("norm_conflict", conflict["title"], *pair, sources)
            # A consultation after a publication does not establish a newer text.
            if "newest_reference" in conflict:
                issue["newest_reference"] = conflict["newest_reference"]
            if "newest_effective" in conflict:
                issue["newest_effective"] = conflict["newest_effective"]
            results.append((key, issue))
        results.extend(changes(previous, book, sources))
        ledger.db.execute(
            "INSERT INTO snapshots VALUES (?,?,?,?,?,?)",
            (uid, day, now, now, encode(sources), signature),
        )
        seen = set()
        for key, issue in results:
            seg = "NORM-" + key
            case = f"BCN:{seg}:{issue['issue']}"
            ledger._observe(
                case, seg, issue, (None, None, None), {"version": uid, "sources": sources}
            )
            seen.add(case)
        for row in ledger.db.execute(
            "SELECT id FROM cases WHERE segment LIKE 'NORM-%' AND present=1"
        ).fetchall():
            if row["id"] not in seen:
                ledger.db.execute("UPDATE cases SET present=0 WHERE id=?", (row["id"],))
                ledger._transition(row["id"], "checking", "import", "absent", version=uid)
        return uid


def refresh(ledger):
    try:
        body = evidence.MATRIX.read_bytes()
    except OSError:
        body = None
    return observe(ledger, body)

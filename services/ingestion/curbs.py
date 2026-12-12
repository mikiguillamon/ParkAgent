"""Cross-check documentary clues about the next use. Never infer the active curb."""

import json
import re
from collections import Counter
from functools import lru_cache

from services.review.schedules import parse

from . import charging, unregulated
from .fetch import CHECK, PIN, ROOT, digest, version
from .inventories import DUM
from .provenance import record, side

free_records = unregulated.free_records

# Reviewed transcription of three B-7ab legends (no personal/free-text fields).
# Open Data BCN · B:SM and Ajuntament de Barcelona · CC BY 4.0, selection 12/12/2026.
# AZL, DUM, idZonaDUM, ID_Suport, ID_Senyal, data_alta, id_sit, data_alta, metres to B05.
PAIRS = (
    ("555", "15524", "4070", "1407825", "2130053", "2022-03-07", "117387", "2026-03-24", 6.32),
    ("5272", "15523", "4069", "1118836", "2141563", "2000-01-01", "109146", "2025-02-13", 9.20),
    ("11028", "15522", "4068", "1120033", "2131496", "2000-01-01", "101036", "2023-08-02", 7.39),
)
PAIR = {uid: row for row in PAIRS for uid in row[:2]}
# A new manifest alone cannot revalidate these extractions.
MIXED_HASHES = {
    "B01": "9ad8520ebb170d1612ee8a75cd7db865dd4fa06026159f23b16f4075e7ff79bc",
    "B02": "b6e925dad85e8c9dbc4599e9de7fe62ca388b744581da17c6d3e6d28c7f1e9a8",
    "B03": "c68ff0a420bce304696dec180adb0bb8cbfa6f3210aa9b621fa8e52535051296",
    "B04": "3f779f536290a0db6596b6a6a49020811f134260c8a84a3d79c1dd6778b767eb",
    "B05": "aa67e9605a716920768be51d9c43ab9cdbeafed512eee25898eb2aae90637a6c",
    "B07": "342db3ba520146e2b61884e4e01f8a60e5dce20bae99ae96e8e98489550b2b67",
    "B08": "33c82b29c80bcc1b78e434e08a458e70732d351555c994423994d33bf174178b",
}


def mixed_context(props, sources):
    uid = props.get("ID_TRAM")
    if uid not in PAIR or props.get("soloEnHorario") != "1" or props.get("incidencias"):
        return None
    blue, dum, _, _, signal, since, *_ = PAIR[uid]
    zone, hours, rate = ("AZL", "99999888", "46") if uid == blue else ("DUM", "99999999", "58")
    if (
        props["TIPUS_TRAM"] != zone
        or props["ID_HORARIO"] != hours
        or props["ID_HORARIO1"] != hours
        or props["ID_TARIFA"] != rate
        or props["ID_TARIFA1"]
        or any(sources.get(k, {}).get("sha256") != expected for k, expected in MIXED_HASHES.items())
    ):
        return None
    return {
        "source": "B04",
        "url": sources["B04"]["url"],
        "id": signal,
        "reference_kind": "Alta del panel en el inventario",
        "reference": since,
        "blue": blue,
        "dum": dum,
        "verified": False,
        "es": "Posible cambio de uso. Laborables de lunes a viernes, DUM de 08:00 a 14:00 y azul de 14:00 a 20:00. Acera sin confirmar.",
        "ca": "Possible canvi d’ús. Feiners de dilluns a divendres, DUM de 08:00 a 14:00 i blava de 14:00 a 20:00. Vorera sense confirmar.",
    }


def blue_case(p, sources):
    uid = p["ID_TRAM"]
    links = []
    for suffix in ("", "1"):
        links.append(f"B02/{p['ID_HORARIO' + suffix]} · B03/{p['ID_TARIFA' + suffix] or '—'}")
    issue = record(
        "blue_hours_only",
        "Azul solo en horario · uso previo y posterior por verificar",
        side("B01", uid, f"{p['ADREÇA']} · " + " / ".join(links)),
        side("B02", p["ID_HORARIO"], f"{p['horario']} · PARQUING_SOLS_DINS_HORARI = 1"),
        sources,
    )
    if mixed_context(p, sources):
        _, dum, code, post, signal, since, reservation, registered, distance = PAIR[uid]
        ticket = " · tique obligatorio" if uid != "11028" else ""
        issue["context"] = [
            side("B01", dum, "DUM próximo, sin correspondencia de acera · B02/99999999 · B03/58"),
            side("B08", code, "DUM de lunes a viernes 08:00–14:00 · soloEnHorario = 1"),
            side("B04", signal, f"B-7ab · azul de lunes a viernes 14:00–20:00 · 2 h{ticket}")
            | {"registered": since},
            side("B05", post, f"Soporte a {distance:.2f} m del azul") | {"registered": since},
            side("B07", reservation, "DUM próxima · laborables de lunes a viernes 08:00–14:00")
            | {"registered": registered},
        ]
    return issue


# Parse clock periods for triage only. Compare ordinary weekdays, never holiday scope,
# arrows, limits, allowed vehicles, or the curb. Any extra text blocks normalisation.
TIME = r"([01]?\d|2[0-3])(?::([0-5]\d))?"
SPAN = rf"(?:de\s+)?{TIME}\s*(?:-|a)\s*{TIME}\s*h"
RESERVATION = re.compile(
    rf"(?:lab(?:orables)?\.?\s*)?(?:de )?(?:dill(?:uns)?|dll)\.?\s*(?:-|a)\s*"
    rf"(div(?:endres)?|dv|diss(?:abtes)?|dss)\.?\s*{SPAN}"
    rf"(?:\s+i\s+{SPAN})?"
    rf"(?:\s+(?:i )?(?:diss(?:abtes)?|dss)\.?\s*{SPAN})?"
    r"\.?(?:\s*temps màx(?:im)?[.:]?\s*30\s*(?:['?]|min(?:uts)?)?)?"
)


def reservation_week(text):
    match = RESERVATION.fullmatch(" ".join(text.lower().split()))
    if not match:
        raise ValueError("Horario B07 sin interpretar")
    last, *parts = match.groups()
    end = "Dv" if last in ("div", "divendres", "dv") else "Ds"
    spans = []
    for start, minute, stop, finish in zip(*[iter(parts)] * 4, strict=True):
        spans.append(
            f"{int(start):02}:{minute or '00'} a {int(stop):02}:{finish or '00'}" if start else ""
        )
    candidate = f"de Dl a {end} de {spans[0]}"
    if spans[1]:
        candidate += " i de " + spans[1]
    if spans[2]:
        candidate += ", Ds de " + spans[2]
    return parse(candidate)


@lru_cache(maxsize=1024)
def compare_reservation(observed, daily, text):
    try:
        extra = reservation_week(text)
        a = parse(observed)
        b = parse(daily)
    except ValueError:
        return "unreadable"
    if a == extra:
        return "both" if b == extra else "B02"
    return "B08" if b == extra else "neither"


def aligned_dum(evidence):
    matches = [r for r in evidence.get("reservations", []) if r["category"] == DUM]
    if len(matches) == 1 and matches[0]["aligned"] and matches[0]["schedule"]:
        return matches[0]
    return None


def other_reservations(props, evidence):
    """Keep every potentially competing use, even without a published schedule."""
    zone = props.get("TIPUS_TRAM")
    return [
        r
        for r in evidence.get("reservations", [])
        if r["aligned"]
        and (zone in {"VM", "AZL", "VR"} or (zone == "DUM" and r["category"] != DUM))
    ]


def overlap_case(p, reservations, sources):
    # Stable order prevents reopening an archived case on mere reordering of the file.
    others = []
    for r in sorted(reservations, key=lambda x: x["id"]):
        label = f"{r['category']} · {r['schedule'] or 'Sin horario publicado'}"
        others.append(
            side("B07", r["id"], label)
            | {
                "category": r["category"],
                "schedule": r["schedule"],
                "registered": r["since"],
                "neighborhood": r.get("neighborhood"),
                "distance_m": r["distance_m"],
                "aligned": r["aligned"],
                "verified": False,
            }
        )
    detail = f"{p['TIPUS_TRAM']} · {p['ADREÇA']} · B02/{p['ID_HORARIO']} · B03/{p['ID_TARIFA']}"
    issue = record(
        "reservation_overlap",
        "Reserva de otro uso alineada · verificar acera y alcance",
        side("B01", p["ID_TRAM"], detail),
        others[0],
        sources,
    )
    issue["context"] = others[1:]
    return issue


def reservation_conflict(props, evidence):
    """A discrepancy or an explicit exception warrants review, not a curb assignment."""
    if props.get("TIPUS_TRAM") != "DUM":
        return False
    candidate = aligned_dum(evidence)
    if not candidate:
        return False
    a = props.get("horario") or ""
    text = candidate["schedule"]
    outcome = compare_reservation(a, a, text)
    return outcome == "neither" or (
        outcome == "unreadable"
        and bool(re.search(r"excepte|nocturn|multiús|motos", text, re.IGNORECASE))
    )


def review_reservation(trace, p, evidence):
    reservation = aligned_dum(evidence)
    if not reservation:
        return
    uid = p["ID_TRAM"]
    cases = trace["cases"].get(uid, [])
    dispute = next((c for c in cases if c["issue"] == "dum_text"), None)
    a = p["horario"] or ""
    b = dispute["right"]["value"] if dispute else a
    text = reservation["schedule"]
    outcome = compare_reservation(a, b, text)
    candidate = side("B07", reservation["id"], text) | {
        "registered": reservation["since"],
        "distance_m": reservation["distance_m"],
        "alignment": outcome,
        "verified": False,
    }
    if dispute:
        # Keep the original question, the same object and the two primary values.
        dispute["context"] = [candidate]
    elif reservation_conflict(p, evidence):
        issue = record(
            "dum_reservation",
            "Reserva DUM próxima · contrastar acera y horarios",
            side("B02", p["ID_HORARIO"], a),
            candidate,
            trace["sources"],
        )
        trace["cases"].setdefault(uid, []).append(issue)


def review_curbs(trace, features, base):
    """Add observations to the review import, leaving the published snapshot untouched."""
    if not {"B01", "B02", "B03"} <= trace["sources"].keys():
        return
    observations = {}
    files = sorted((base / "via").glob("*/evidencias.json"))
    if files:
        body = files[-1].read_bytes()
        via = json.loads(body)
        observations = via["by_segment"]
        if (
            via["metadata"]["base"] != trace["version"]
            or observations.keys() != {f["properties"]["ID_TRAM"] for f in features}
            or any(
                via["sources"][k]["sha256"] != trace["sources"][k]["sha256"]
                for k in ("B01", "B02", "B03", "B08")
            )
        ):
            raise ValueError("Capa de reservas incompleta o de otro corte")
        for key in ("B04", "B05", "B07", "B10"):
            trace["sources"][key] = via["sources"][key]
        trace["sources"]["B07"]["context_sha256"] = digest(body)
        unregulated.review(trace)
        charging.review(trace)
    for feature in features:
        p = feature["properties"]
        uid = p["ID_TRAM"]
        if p.get("TIPUS_TRAM") == "AZL" and p.get("soloEnHorario") == "1":
            trace["cases"].setdefault(uid, []).append(blue_case(p, trace["sources"]))
        evidence = observations.get(uid, {})
        if reservations := other_reservations(p, evidence):
            issue = overlap_case(p, reservations, trace["sources"])
            trace["cases"].setdefault(uid, []).append(issue)
        if evidence and p.get("TIPUS_TRAM") == "DUM":
            review_reservation(trace, p, evidence)


def report():
    """Reproduce the whole join from checked local inputs. No field or review DB."""
    from .dum import compare
    from .fetch import read_checked
    from .tables import load_series

    base = ROOT / "Data/derived/BCN" / version()[:12]
    trace = json.loads((base / "discrepancias.json").read_bytes())
    layer = json.loads((base / "tramos.geojson").read_bytes())
    tables, history = load_series(json.loads(PIN.read_bytes())["files"])
    documented = json.loads(CHECK.read_bytes())
    comparison = compare(tables, documented["feeds"])
    if comparison != documented["comparison"] or layer["version"] != trace["version"]:
        raise ValueError("Contraste DUM o inventario distinto de la referencia")
    review_curbs(trace, layer["features"], base)
    by_zone = Counter()
    for feature in layer["features"]:
        p = feature["properties"]
        by_zone[f"{p['TIPUS_TRAM']}/{p.get('soloEnHorario')}"] += 1
    flags = comparison["flags_by_id"]
    zones = json.loads(read_checked(documented["feeds"]["B08"]))["result"]["ListaDUMS"]["ZonaDUM"]
    return {
        "version": trace["version"],
        "periods": [row["period"] for row in history],
        "B02": Counter(s["PARQUING_SOLS_DINS_HORARI"] for s in tables["B02"]),
        "B08": Counter(z["horario"]["soloEnHorario"] for z in zones),
        "B01_B02": by_zone,
        "matched": comparison["matched"],
        "B01_only": len(flags["dum_missing"]),
        "B08_only": len(comparison["only_in_b08"]),
        "time": len(flags["dum_text"]),
        "flag": len(flags["dum_hours_only"]),
        "both": len(set(flags["dum_text"]) & set(flags["dum_hours_only"])),
        "additional_reviews": Counter(
            c["issue"]
            for items in trace["cases"].values()
            for c in items
            if c["issue"] in {"blue_hours_only", "dum_reservation", "reservation_overlap"}
        ),
        "aligned_B07_among_time_conflicts": Counter(
            c["context"][0]["alignment"]
            for items in trace["cases"].values()
            for c in items
            if c["issue"] == "dum_text" and c.get("context")
        ),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, ensure_ascii=False))

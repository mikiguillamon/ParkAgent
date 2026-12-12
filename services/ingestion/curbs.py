"""Cross-check documentary clues about the next use. Never infer the active curb."""

import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from services.review.schedules import parse

from . import charging, current, fiscal, holidays, unregulated
from .area import WINDOWS
from .fetch import CHECK, PIN, ROOT, digest, version
from .inventories import DUM
from .provenance import record, side

free_records = unregulated.free_records

SIGN_PATH = Path(__file__).with_name("area-signs.json")
SIGN_SHA = "a342b9cf4ca2450751a47ef519c3d8042135aa07242c875e25f13c72a28a1f22"


@lru_cache(maxsize=1)
def _sign_index(path, stamp, expected):
    raw = path.read_bytes()
    return json.loads(raw) if digest(raw) == expected else None


def _sign_data(sources, data=None):
    if data is None:
        try:
            stat = SIGN_PATH.stat()
            data = _sign_index(
                SIGN_PATH, (stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns), SIGN_SHA
            )
        except OSError:
            return None
    if data and all(
        (sources or {}).get(k, {}).get("sha256") == h for k, h in data["hashes"].items()
    ):
        return data
    return None


def area_signs_ready(sources, data=None):
    return _sign_data(sources, data) is not None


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


# Open Data BCN · Ajuntament de Barcelona · CC BY 4.0, selection 12/12/2026.
# Isolated posts are often missing from the old type-based street preview.
SIGN_CODES = (
    "A-21",
    "A-22",
    "A-23",
    "A-24",
    "A-25",
    "A-27",
    "A-28",
    "CAJ_BCNETA",
    "CAJBCNETA",
    "M40",
    "M41",
    "B-7ab",
    "B-8ab",
    "B-9ab",
    "MultiusResid",
    "MontjuicZ10",
)
SIGN_LABELS = {
    "12": ("Laborables de lunes a sábado 08–20 h", "Feiners de dilluns a dissabte 08–20 h"),
    "13": ("Laborables de lunes a viernes 08–20 h", "Feiners de dilluns a divendres 08–20 h"),
    "22": ("Laborables de lunes a viernes 08–22 h", "Feiners de dilluns a divendres 08–22 h"),
    "81": ("Laborables de lunes a sábado 09–20 h", "Feiners de dilluns a dissabte 09–20 h"),
    "82": ("Laborables de lunes a viernes 09–20 h", "Feiners de dilluns a divendres 09–20 h"),
    "83": (
        "Lunes a viernes 09–20 h y sábado 09–14 h",
        "Dilluns a divendres 09–20 h i dissabte 09–14 h",
    ),
    "85": ("Cada día 09–20 h, festivos incluidos", "Cada dia 09–20 h, festius inclosos"),
    "dual": ("Dos horarios en el mismo panel", "Dos horaris al mateix panell"),
    "split5": ("Lunes a viernes 09–14 y 16–20 h", "Dilluns a divendres 09–14 i 16–20 h"),
    "split6": ("Lunes a sábado 09–14 y 16–20 h", "Dilluns a dissabte 09–14 i 16–20 h"),
    "exclusive": ("Exclusiva de residentes 08–20 h", "Exclusiva de residents 08–20 h"),
    "all": ("Exclusiva de residentes 24 h", "Exclusiva de residents 24 h"),
    "event": ("Reserva vinculada a eventos de Montjuïc", "Reserva vinculada a actes de Montjuïc"),
    "mixed": (
        "Verde tras la DUM, lunes a viernes 11–20 h",
        "Verda després de la DUM, dilluns a divendres 11–20 h",
    ),
}
SIGN_LABELS["resident"] = tuple(
    a + b
    for a, b in zip(
        SIGN_LABELS["12"],
        (" · Residentes de lunes a viernes", " · Residents de dilluns a divendres"),
        strict=True,
    )
)


def _classify(code, text):
    """Retain a reviewed class only. Extra or ambiguous clauses cannot be accepted."""
    if not text:
        return "empty"
    if code.startswith("Montjuic") and "esdeveniment" in text:
        return "event"
    if code.startswith("A-28") and "exclusiu residents" in text:
        return (
            "all"
            if "residents 24h" in text
            else "exclusive"
            if "residents 8-20" in text
            else "unknown"
        )
    if code == "B-8ab" and "verda" in text and "11 a 20" in text and "dill a div" in text:
        return "mixed"
    if not code.startswith(("A-25", "A-27")):
        return "unknown"
    # Reduce only punctuation, spacing and the few documented abbreviations.
    t = re.sub(r"\s*-\s*", "-", text.replace(" h", "h"))
    t = re.sub(r"\blab(?:orables)?\.? de dill(?:uns)? a ", "", t)
    t = t.removeprefix("tiquet de control obligatori ")
    t = re.sub(r"\bdiv(?:endres)? (?:de )?", "dv ", t)
    t = re.sub(r"\bdiss(?:abtes?)? (?:de )?", "ds ", t)
    if t.count("9-20h") > 1 or ("9-20h" in t and "16-20h" in t):
        return "dual"
    if re.fullmatch(r"ds 8-20h resident(?:e)?s:? dv 8-20h", t):
        return "resident"
    if t in ("dv 9-20h i ds 9-14h", "dv 9-20h ds 9-14h"):
        return "83"
    return {
        "dv 8-20h": "13",
        "ds 8-20h": "12",
        "dv 8-22h": "22",
        "dv 9-20h": "82",
        "ds 9-20h": "81",
        "de dilluns a diumenges 9-20h inclòs festius": "85",
        "dv 9-14 i 16-20h": "split5",
        "ds 9-14 i 16-20h": "split6",
    }.get(t, "unknown")


def build_sign_index(*, base=None, manifest=None, when=None, revision=None):
    """Rebuild, without writing or copying any legend or contact field."""
    import math
    from collections import defaultdict

    import shapely as geo
    from shapely.geometry import shape

    from .audit import PROJECT
    from .inventories import day, metro_coordinates, registered, rows, usable
    from .street import DEFAULT_DAY
    from .street_sources import STREET_PIN

    revision = revision or version()
    base = base or ROOT / "Data/derived/BCN" / revision[:12]
    when = when or DEFAULT_DAY
    area = json.loads((base / "tramos.geojson").read_bytes())
    files = json.loads((manifest or STREET_PIN).read_bytes())["files"]
    trace = json.loads((base / "discrepancias.json").read_bytes())
    if area["version"] != trace["version"] or trace["version"] != revision:
        raise ValueError("Revisar el cruce de señales con AREA")
    hashes = {k: trace["sources"][k]["sha256"] for k in ("B01", "B02")}
    for k in ("B04", "B05", "BCN-TIP"):
        if files[k]["license_expression"] != "CC-BY-4.0":
            raise ValueError("Revisar la licencia de " + k)
        hashes[k] = files[k]["sha256"]
    types = defaultdict(set)
    for r in rows(files, "BCN-TIP"):
        types[r["Codi_Senyal"]].add(r["Descripció_Senyal"].strip())
    posts = {
        r["ID_Suport"]: metro_coordinates(r) for r in rows(files, "B05") if registered(r, when)
    }
    panels = defaultdict(list)
    for r in rows(files, "B04"):
        code, post = r["Codi_Senyal"], r["ID_Suport"]
        if not registered(r, when) or post not in posts:
            continue
        text = " ".join(r["Desc_Llegenda"].lower().split())
        if not code.startswith(SIGN_CODES) and not (
            code in {"CAJ", "C-31e", "C-33a"}
            and re.search(r"\b(?:blava|verda|residents?|residentes?)\b", text)
        ):
            continue
        if not math.dist(posts[post], metro_coordinates(r)) <= 1 or not usable(
            geo.Point(posts[post])
        ):
            raise ValueError("Soporte B05 de AREA sin confirmar")
        panels[post].append(
            [r["ID_Senyal"], code, day(r["Data_Alta"]).isoformat(), _classify(code, text)]
        )
    keys = sorted(panels)
    idx = geo.STRtree([geo.Point(posts[k]) for k in keys])
    result = {}
    labels = {}
    for feature in area["features"]:
        p = feature["properties"]
        if p["TIPUS_TRAM"] not in ("AZL", "VM"):
            continue
        line = geo.transform(shape(feature["geometry"]), PROJECT.transform, interleaved=False)
        if not usable(line):
            continue
        matches = []
        for i in idx.query(line, predicate="dwithin", distance=6):
            post = keys[i]
            distance = round(line.distance(geo.Point(posts[post])), 2)
            for row in panels[post]:
                matches.append([*row, post, distance])
                code = row[1]
                if len(types[code]) == 1:
                    labels[code] = next(iter(types[code]))
        if matches:
            result[p["ID_TRAM"]] = sorted(matches)
    return (
        json.dumps(
            {
                "as_of": when.isoformat(),
                "attribution": "Ajuntament de Barcelona · Open Data BCN · B:SM · CC BY 4.0 · selección, normalización y cruce espacial de ParkAgent",
                "hashes": hashes,
                "types": labels,
                "columns": ["id", "code", "since", "schedule_key", "post", "distance_m"],
                "by_segment": result,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()


def _zone(code):
    if code.startswith(("A-25", "CAJ_BCNETABLAU")):
        return "AZL"
    if code.startswith("A-27"):
        return "VM"
    if code.startswith(("A-28", "CAJ_BCNETAVERD", "CAJBCNETA", "MultiusResid", "B-9ab")):
        return "VR"
    return "other"


def area_signs(props, env, sources, data=None):
    """Compare nearby panel schedules, never infer the regulated curb."""
    if props.get("TIPUS_TRAM") not in {"VM", "AZL"}:
        return []
    data = _sign_data(sources, data)
    index = {x[0]: x for x in data["by_segment"].get(props["ID_TRAM"], [])} if data else {}
    for post in env.get("posts", []):
        for s in post["signals"]:
            code = s["code"]
            if not code.startswith(SIGN_CODES):
                continue
            uid = s["id"]
            original = index.get(uid)
            if (
                not original
                or (s.get("label") and s["label"] != data["types"].get(code))
                or (code, s["since"], post["id"], post["distance_m"])
                != (
                    original[1],
                    original[2],
                    original[4],
                    original[5],
                )
            ):
                index[uid] = [uid, code, s["since"], "unverified", post["id"], post["distance_m"]]
    result = []
    for uid, code, since, group, post, distance in sorted(index.values()):
        zone = _zone(code)
        obsolete = "OBSO" in code or "FIN" in code
        es, ca = SIGN_LABELS.get(group, (None, None))
        key = "12" if group == "resident" else group
        matches = (
            not obsolete
            and zone == props["TIPUS_TRAM"]
            and key in WINDOWS
            and props.get("ID_HORARIO") == props.get("ID_HORARIO1") == key
            and props.get("horario") == props.get("horario1") == WINDOWS[key]
        )
        result.append(
            {
                "id": uid,
                "code": code,
                "post": post,
                "since": since,
                "distance_m": distance,
                "label": data["types"].get(code) if data else None,
                "legend": es,
                "legend_ca": ca,
                "reviewed": group not in ("unverified", "unknown"),
                "zone": zone,
                "schedule_key": group,
                "obsolete": obsolete,
                "matches": matches,
            }
        )
    return result


def _sign_warning(trace):
    """Unverified supplementary coverage is a city-wide review item."""
    registry = trace["sources"]
    try:
        raw = SIGN_PATH.read_bytes()
        actual = digest(raw)
    except OSError:
        actual = None
    registry["AREA-INDEX"] = {
        "name": "Índice de señales AREA",
        "publisher": "ParkAgent",
        "sha256": SIGN_SHA,
        "reference": "2026-12-12",
        "reference_kind": "Corte revisado",
        "effective_at": None,
    }
    pair = [side("AREA-INDEX", "esperado", SIGN_SHA), side("AREA-INDEX", "instalado", actual)]
    if actual == SIGN_SHA:
        pair = []
        for key, expected in json.loads(raw)["hashes"].items():
            observed = registry[key]
            if observed["sha256"] != expected:
                pair.extend(
                    (
                        side("AREA-INDEX", key, expected),
                        side(key, observed["distribution_url"], observed["sha256"]),
                    )
                )
    issue = record("area_sign_source", "Actualizar contraste de señales AREA", *pair[:2], registry)
    issue["context"] = pair[2:]
    trace["cases"]["AREA-SIGNS"] = [issue]


def area_sign_case(p, panels, sources):
    """Keep the generic type, the concrete panel and the timetable distinct."""
    typed = {"A-25a", "A-25b", "A-25c"}
    matches = all(r["matches"] for r in panels)
    if matches and not any(r["code"] in typed for r in panels):
        return None
    schedule = side("B02", p["ID_HORARIO"], p["horario"])
    context = [side("B01", p["ID_TRAM"], p["ADREÇA"]) | {"zone": p["TIPUS_TRAM"]}]
    for panel in sorted(
        panels, key=lambda x: (x["matches"], not x["legend"], x["code"] not in typed, x["id"])
    ):
        concrete = side("B04", panel["id"], panel["legend"]) | {
            "registered": panel["since"],
            "matches": panel["matches"],
            "reviewed": panel["reviewed"],
            "code": panel["code"],
            "post": panel["post"],
            "obsolete": panel["obsolete"],
            "zone": panel["zone"],
            "schedule_key": panel["schedule_key"],
            "verified": False,
        }
        generic = side("BCN-TIP", panel["code"], panel["label"])
        post = side("B05", panel["post"], f"Soporte a {panel['distance_m']:.2f} m del tramo")
        # Compare with the actual legend when it is different. Otherwise it is
        # the catalogue type, not the sign itself, which contradicts the hours.
        pair = [generic, concrete] if matches else [concrete, generic]
        context.extend([*pair, post])
    issue = record(
        "area_sign",
        "Azul · contrastar leyenda y tipo de señal"
        if matches
        else "AREA · horario o uso de la señal sin confirmar",
        schedule,
        context.pop(1),
        sources,
    )
    issue["context"] = context
    return issue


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


def read_checks(trace, path, body, via):
    """Load only the sidecar pinned to this exact street layer and edition."""
    if "checks_sha256" not in trace:
        return {}
    raw = (path.parent / "checks.json").read_bytes()
    if digest(raw) != trace["checks_sha256"]:
        raise ValueError("Contrastes modificados")
    data = json.loads(raw)
    signs, lots, sources = data["signs"], data["lots"], via["sources"]
    if (
        data["base"] != trace["version"]
        or data["street_sha256"] != digest(body)
        or signs["as_of"] != via["metadata"]["as_of"]
        or lots["as_of"] != signs["as_of"]
        or set(signs["hashes"]) != {"B01", "B02", "B04", "B05", "BCN-TIP"}
        or not area_signs_ready(sources, signs)
        or not unregulated.validated(sources, lots)
        or any(lots[k] != sources[k]["sha256"] for k in ("B01", "B10"))
        or set(data["current"]) != {"B01", "B02", "B03"}
    ):
        raise ValueError("Contrastes incompletos o de otro corte")
    return data


def review_curbs(trace, features, base):
    """Add observations to the review import, leaving the published snapshot untouched."""
    if not {"B01", "B02", "B03"} <= trace["sources"].keys():
        return
    observations = {}
    checks = {}
    files = sorted((base / "via").glob("*/evidencias.json"))
    if not files and "checks_sha256" in trace:
        raise ValueError("Falta la capa de vía pública")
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
        for key in ("B04", "B05", "B07", "B10", "BCN-TIP"):
            trace["sources"][key] = via["sources"][key]
        trace["sources"]["B07"]["context_sha256"] = digest(body)
        checks = read_checks(trace, files[-1], body, via)
        if checks:
            current.review(trace, checks["current"])
            current.review(trace, checks.get("pending", {}), pending=True)
            holidays.review(trace, checks["calendar"])
            fiscal.review(trace, checks.get("fiscal", {}))
        if not area_signs_ready(trace["sources"], checks.get("signs")):
            _sign_warning(trace)
        unregulated.review(trace, checks.get("lots"))
        charging.review(trace)
    for feature in features:
        p = feature["properties"]
        uid = p["ID_TRAM"]
        if p.get("TIPUS_TRAM") == "AZL" and p.get("soloEnHorario") == "1":
            trace["cases"].setdefault(uid, []).append(blue_case(p, trace["sources"]))
        evidence = observations.get(uid, {})
        if (
            observations
            and (signs := area_signs(p, evidence, trace["sources"], checks.get("signs")))
            and (issue := area_sign_case(p, signs, trace["sources"]))
        ):
            trace["cases"].setdefault(uid, []).append(issue)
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

    if build_sign_index() != SIGN_PATH.read_bytes() or digest(SIGN_PATH.read_bytes()) != SIGN_SHA:
        raise ValueError("El contraste de señales no coincide con los inventarios fijados")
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
            if c["issue"]
            in {"area_sign", "blue_hours_only", "dum_reservation", "reservation_overlap"}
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

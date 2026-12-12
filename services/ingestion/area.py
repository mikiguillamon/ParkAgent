"""Reviewed sources for ordinary quotes. These are never parking permission rules."""

import json
from datetime import date

from .fetch import PIN, digest
from .provenance import record, side

EVIDENCE = PIN.with_name("of-312.json")
CHECKSUM = "2624a5a971fe99b04948b86079a8ace5e746b359b89746e1d776eb42d2c71acf"
VH_EVIDENCE = PIN.with_name("horarios.json")
VH_CHECKSUM = "e946fd343f760951946f38b8e5cc95022131f67f48022e8a65a7a06e689217ef"
# Only combinations documented in this B03. The last number is an estimate ceiling,
# not a signed maximum. For 46, keep 60 even though B03 lists two hours.
GATES = {
    ("AZL", "46", "A"): ("A", 60),
    ("AZL", "47", "B"): ("B", 120),
    ("VM", "53", "MA1"): ("A", 60),
    ("VM", "54", "MA2"): ("A", 120),
    ("VM", "56", "MB2"): ("B", 120),
}
# Complete B02 descriptions, including the holiday marker. No football exceptions.
WINDOWS = {
    "12": "de Dl a Ds de 08:00 a 20:00",
    "13": "de Dl a Dv de 08:00 a 20:00",
    "81": "de Dl a Ds  de 09:00 a 20:00",
    "82": "de Dl a Dv  de 09:00 a 20:00",
    "83": "de Dl a Dv de 09:00 a 20:00, Ds de 09:00 a 14:00",
    "85": "de Dl a Dg de 09:00 a 20:00 - inclòs festius",
    "99999888": "de Dl a Dv  de 14:00 a 20:00",
}
BEACH = {
    "ICARIA": ("Joan Miró – Llacuna", "AZL", "B", "82"),
    "SALVADOR ESPRIU": ("Frederic Mompou – Llacuna", "VM", "MB2", "13"),
}


def read_evidence(path=EVIDENCE):
    raw = path.read_bytes()
    if digest(raw) != CHECKSUM:
        raise ValueError("Revisar el extracto de la ordenanza y el calendario")
    data = json.loads(raw)
    for year, days in data["holidays"].items():
        if len({date.fromisoformat(year + "-" + d) for d in days}) != 14:
            raise ValueError("Calendario incompleto")
    return data


PUBLIC = read_evidence()
SOURCES = PUBLIC["sources"]


def read_vh(path=VH_EVIDENCE):
    raw = path.read_bytes()
    if digest(raw) != VH_CHECKSUM:
        raise ValueError("Revisar el aviso de horario de VH")
    return json.loads(raw)


VH = read_vh()

# Two manual checks of the public, indicative viewer. It exposes the address
# and type, without the B01 ID or the date on which the hours took effect.
MAP_SOURCE = {
    "name": "Plano orientativo de AREA",
    "publisher": "Barcelona de Serveis Municipals",
    "url": "https://areaverda.cat/es/plano",
    "terms": "https://bsmsa.cat/es/aviso-legal-i-privacidad",
    "reference": "2026-12-12",
    "reference_kind": "Consulta visual del plano, sin fecha de vigencia",
    "retrieved_at": "2026-12-12T19:55:28+00:00",
    "effective_at": None,
    "sha256": None,
}
# Address, family, observed hours (normalised to a B02 template), capacity.
MAP_CHECKS = {
    "19": ("ALI BEI, 42, C", "VM", "13", "9"),
    "3687": ("ALI BEI, 32, C", "AZL", "82", "6"),
}


def map_check(p):
    observed = MAP_CHECKS.get(p["ID_TRAM"])
    if not observed or (p.get("ADREÇA"), p["TIPUS_TRAM"]) != observed[:2]:
        return None
    address, zone, hours, capacity = observed
    return {
        "locator": f"{address} ({zone})",
        "hours": WINDOWS[hours],
        "capacity": capacity,
        "agrees": p.get("horario") == p.get("horario1") == WINDOWS[hours],
    }


def vh_candidate(p):
    """The neighborhood can raise a question, never assign the VH pilot to a curb."""
    return (
        p.get("TIPUS_TRAM") == "VM"
        and p.get("barrio") in {"Montbau", "Sant Genís dels Agudells"}
        and p.get("horario") in (WINDOWS["12"], WINDOWS["13"])
    )


def validate_tables(tables):
    pinned = json.loads(PIN.with_name("metricas.json").read_bytes())["history"][-1]["tables"]
    for key in ("B03", "B02"):
        if tables[key].get("csv_sha256") != pinned[key]["csv_sha256"]:
            raise ValueError(f"Cambio en {key}. Revisar tarifas, horarios y distintivos")


def season_mismatch(p, day=None):
    """Street names only select candidates to withhold, never assign a new zone."""
    street = (p.get("ADREÇA") or "").split(",")[0]
    if street not in BEACH or p.get("TIPUS_TRAM") not in {"VM", "AZL"}:
        return None
    # An autumn match cannot reconstruct the previous use, including beach season.
    if day and day.isoformat() < SOURCES["BCN41187"]["effective_at"]:
        return street
    _, zone, code, hours = BEACH[street]
    if (p["TIPUS_TRAM"], p["tarifa"], p["ID_HORARIO"]) == (zone, code, hours):
        return None
    return street


def season_question(p, registry):
    street = season_mismatch(p)
    if not street and (previous := season_mismatch(p, date(2026, 9, 30))):
        return record(
            "season_area",
            "Cambio de uso anterior a octubre · verificar acera y temporada",
            side(
                "B01",
                p["ID_TRAM"],
                f"{p['ADREÇA']} · {p['TIPUS_TRAM']} · {p['tarifa']} · B02/{p['ID_HORARIO']} · {p['horario']}",
            ),
            side(
                "BCN41187",
                f"41187/{previous}",
                f"{BEACH[previous][0]} · fin de regulación especial de playa el 30/09/2026. Falta delimitar el uso previo.",
            ),
            registry,
        )
    if not street:
        return None
    stretch, zone, _, hours = BEACH[street]
    return record(
        "season_area",
        "Posible cambio de temporada · comprobar ámbito y acera",
        side(
            "B01",
            p["ID_TRAM"],
            f"{p['ADREÇA']} · {p['TIPUS_TRAM']} · {p['tarifa']} · B02/{p['ID_HORARIO']} · {p['horario']}",
        ),
        side(
            "BCN41187",
            f"41187/{street}",
            f"{stretch} · {zone} · B · {WINDOWS[hours]} · sin correspondencia de acera",
        ),
        registry,
    )


def review_prices(trace, features):
    """Attach the detector to new ledger snapshots, keeping historical files intact."""
    registry = trace["sources"]
    if not {"B01", "B02", "B03"} <= registry.keys():
        return
    registry.update(SOURCES)
    registry["AREA-VH"] = VH
    registry["AREA-MAP"] = MAP_SOURCE
    for f in features:
        p = f["properties"]
        check = map_check(p)
        if check and check["capacity"] != p.get("PLACES"):
            issue = record(
                "area_map",
                "Contrastar capacidad con el plano de AREA",
                side(
                    "B01",
                    p["ID_TRAM"],
                    f"{p['ADREÇA']} · {p['PLACES']} plazas · B02/{p['ID_HORARIO']}",
                ),
                side(
                    "AREA-MAP", check["locator"], f"{check['capacity']} plazas · {check['hours']}"
                ),
                registry,
            )
            issue["context"] = [side("B02", p["ID_HORARIO"], p["horario"])]
            # A visual observation does not date the underlying record.
            issue["newest_reference"] = None
            trace["cases"].setdefault(p["ID_TRAM"], []).append(issue)
        if check and not check["agrees"]:
            issue = record(
                "area_map_hours",
                "Contrastar horario con el plano de AREA",
                side("B02", p["ID_HORARIO"], p["horario"]),
                side("AREA-MAP", check["locator"], check["hours"]),
                registry,
            )
            issue["context"] = [side("B01", p["ID_TRAM"], p["ADREÇA"])]
            issue["newest_reference"] = None
            trace["cases"].setdefault(p["ID_TRAM"], []).append(issue)
        issue = season_question(p, registry)
        if issue:
            trace["cases"].setdefault(p["ID_TRAM"], []).append(issue)
        if vh_candidate(p):
            issue = record(
                "hours_vh",
                "Posible ampliación del horario en VH · verificar ámbito y continuidad",
                side("B02", p["ID_HORARIO"], f"B01/{p['ID_TRAM']} · {p['horario']}"),
                side(
                    "AREA-VH",
                    VH["id"],
                    "Piloto VH · no residentes · lunes a viernes laborables 08:00–22:00",
                ),
                registry,
            )
            trace["cases"].setdefault(p["ID_TRAM"], []).append(issue)
    # A citywide ambiguity about ECO in an episode, not thousands of curb conflicts.
    for key in ("AREA-AZL", "AREA-VM"):
        trace["cases"][key] = [
            record(
                "episode_eco",
                "ECO durante un episodio · recargo por hora",
                side("OF312", "202610021075/A.2.1", "ECO exento del incremento (0 €/h)"),
                side(
                    key,
                    registry[key]["id"],
                    "La explicación de +2 €/h solo exceptúa 0. No aclara la exención ECO.",
                ),
                registry,
            )
        ]

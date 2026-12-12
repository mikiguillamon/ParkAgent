"""Published AREA fee-free windows for ordinary cars, independent of permission."""

from datetime import datetime, time, timedelta

from services.ingestion.area import MAP_SOURCE, map_check
from services.ingestion.curbs import area_signs, area_signs_ready

from . import evidence, prices
from .windows import week

# The B01 edition was checked against B02/B03, municipal notices and local exceptions.
# Pin the CSV (a repackaged ZIP is not a new timetable). City validates B02/B03.
TRAMS = "fd278b4aadfb2855bb67bc2b792fa5a654ec04edf29627daff6284044add34f5"
INPUTS = ("B01", "B02", "B03", "B04", "B05", "BCN-TIP", "B07", "B10")


def checked_inventory(sources, street_date, book):
    """Require a complete cross-check since the review, even on a portable seed."""
    if (
        not book
        or not street_date
        or sources.get("B01", {}).get("csv_sha256") != TRAMS
        or not area_signs_ready(sources)
    ):
        return False
    try:
        checked = [datetime.fromisoformat(sources[k]["retrieved_at"]) for k in INPUTS]
        return (
            all(dt.tzinfo for dt in checked)
            and all(sources[k].get("sha256") for k in INPUTS)
            and all(sources[k]["period"] == sources["B01"]["period"] for k in ("B02", "B03"))
            and min(street_date, min(checked).astimezone(evidence.BCN).date().isoformat())
            >= book["reviewed"]
        )
    except (KeyError, TypeError, ValueError):
        return False


def next_opening(props, start, book, keys):
    """Check every intervening date, including the day the meter starts again."""
    weekly = week(props["horario"])
    if not weekly:
        return None
    for offset in range(8):
        day = start.date() + timedelta(days=offset)
        if not evidence.available(book, keys, day):
            return None
        holiday = prices.holiday(day)
        if holiday is None or (holiday and props["ID_HORARIO"] != "85"):
            return None
        for at, _ in weekly[day.weekday()]:
            opening = datetime.combine(day, time.fromisoformat(at), start.tzinfo)
            if opening > start:
                return opening
    return None


def _panels(signs, sources, date):
    for sign in signs:
        yield {
            "id": "B04/" + sign["id"],
            "source": "B04",
            "url": sources["B04"]["url"],
            "name": "Ajuntament de Barcelona · B04",
            "locator": f"{sign['code']} · {sign['id']} · {sign['distance_m']} m",
            "reviewed": date,
            "es": "Señal cercana, acera sin confirmar. "
            + (sign["legend"] or "Horario sin contrastar."),
            "ca": "Senyal proper, vorera sense confirmar. "
            + (sign["legend_ca"] or "Horari sense contrastar."),
        }


def annotate(quote, props, env, sources, book, keys, *, detail):
    """Only annotate a zero metered fee from assessment. Never manufacture a total."""
    timing = quote["timing"]
    if (
        props["TIPUS_TRAM"] not in ("AZL", "VM")
        or timing["state"] not in ("outside", "mixed")
        or quote["group"] == "excluded"
    ):
        return
    free = [p for p in timing["parts"] if p["reason"] == "outside" and p["fee_cents"] == 0]
    if not free:
        return
    if not sources or not all(k in env for k in ("flags", "posts", "reservations", "works")):
        quote["area_check"] = "inventory"
        return
    signs = area_signs(props, env, sources)
    control = map_check(props)
    if control and not control["agrees"]:
        quote["area_check"] = "inventory"
        return
    if detail and signs:
        quote["evidence"][:0] = _panels(signs, sources, book["reviewed"])
    if any(not s["matches"] for s in signs):
        quote["area_check"] = "sign"
        return
    rule = "vm_schedule" if props["TIPUS_TRAM"] == "VM" else "azl_schedule"
    required = (*keys, rule, "meter_out")
    marked = False
    for part in free:
        start = datetime.fromisoformat(part["start"]).astimezone(evidence.BCN)
        # This edition describes current conditions, not historic changes of use.
        if start.date().isoformat() < book["reviewed"]:
            quote["area_check"] = "inventory"
            continue
        opening = next_opening(props, start, book, required)
        if not opening or opening < datetime.fromisoformat(part["end"]):
            continue
        until = opening.isoformat()
        part["area_free_until"] = until
        part["evidence"].extend(("meter_out", "area_hours"))
        marked = True
        if (
            timing["state"] == "outside"
            and len(timing["parts"]) == 1
            and quote["fee_kind"] == "outside"
            and quote["fee_cents"] == 0
            and quote["first_action"] is None
        ):
            quote["area_free_until"] = until
    if detail and marked:
        # A nearby reservation does not establish a different use of this curb.
        # Surface the context already recorded by the street inventory.
        quote["nearby_reservation"] = bool(env["reservations"])
        hours = sources["B02"]
        quote["evidence"][:0] = [
            {
                "id": "area_hours",
                "source": "B02",
                "url": hours["url"],
                "name": "Open Data BCN · B:SM",
                "locator": f"B01/{props['ID_TRAM']} · B02/{props['ID_HORARIO']}",
                "reviewed": book["reviewed"],
                "es": f"Horario del tramo · {props['horario']}. Publicación del archivo {hours['reference']}.",
                "ca": f"Horari del tram · {props['horario']}. Publicació de l’arxiu {hours['reference']}.",
            },
            *evidence.explain(book, ["meter_out"]),
        ]
        if control:
            quote["evidence"].insert(
                1,
                {
                    "id": "area_map",
                    "name": MAP_SOURCE["name"],
                    "source": "AREA-MAP",
                    "locator": control["locator"],
                    "reviewed": MAP_SOURCE["reference"],
                    "url": MAP_SOURCE["url"],
                    "es": "El horario coincide con la consulta al plano de AREA."
                    + (
                        f" Capacidad en revisión. El plano indica {control['capacity']} plazas y el inventario {props['PLACES']}."
                        if control["capacity"] != props["PLACES"]
                        else ""
                    ),
                    "ca": "L’horari coincideix amb la consulta al plànol d’AREA."
                    + (
                        f" Capacitat en revisió. El plànol indica {control['capacity']} places i l’inventari {props['PLACES']}."
                        if control["capacity"] != props["PLACES"]
                        else ""
                    ),
                },
            )

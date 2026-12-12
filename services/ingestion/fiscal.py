"""Watch the municipality's own OF 3.12 extract. A new file cannot amend rates."""

import subprocess
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import urljoin

from services.app import evidence

from . import fetch
from .provenance import record, side


class TaxLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.href = None
        self.label = ""

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = ""

    def handle_data(self, data):
        if self.href:
            self.label += data

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            label = " ".join(self.label.lower().split())
            if label.startswith("3.12 ") and "estacionament regulat" in label:
                self.links.append(urljoin(fetch.TAX_INDEX, self.href))
            self.href = None


def collect():
    book = evidence.verified()
    if not book:
        return {"status": "unavailable"}
    original = book["sources"]["OF312"]
    reviewed = original["corroboration"]
    try:
        index = fetch.download(fetch.TAX_INDEX, "html", limit=2 * 1024**2)
        parser = TaxLinks()
        parser.feed(index.decode("utf-8"))
        parser.close()
        if len(parser.links) != 1 or not fetch.TAX_PDF.fullmatch(parser.links[0]):
            return {"status": "unavailable"}
        url = parser.links[0]
        body = fetch.download(url, "pdf", limit=8 * 1024**2)
        if not body.startswith(b"%PDF-") or b"%%EOF" not in body[-1024:]:
            return {"status": "unavailable"}
    except (ValueError, subprocess.SubprocessError):
        return {"status": "unavailable"}
    sha = fetch.archive(body)
    common = {
        "name": "OF 3.12 · extracto municipal",
        "publisher": original["publisher"],
        "terms_url": original["terms"],
        "license": original["license"],
        "reference": None,
        "reference_kind": "Sin fecha de publicación acreditada para el extracto",
        "effective_at": None,
    }
    return {
        "status": "match" if sha == reviewed["sha256"] else "changed",
        "reviewed": common | reviewed | {"id": original["id"]},
        "source": common
        | {
            "url": url,
            "index": fetch.TAX_INDEX,
            "sha256": sha,
            "retrieved_at": datetime.now(UTC).isoformat(),
        },
    }


def review(trace, check):
    if check.get("status") != "changed":
        return
    old, new = check["reviewed"], check["source"]
    trace["sources"].update({"OF312-BASE": old, "OF312-PDF": new})
    issue = record(
        "fiscal_document",
        "Cambio en el documento de tarifas de Hacienda",
        side("OF312-BASE", old["id"], old["sha256"]),
        side("OF312-PDF", new["url"], new["sha256"]),
        trace["sources"],
    )
    if new["retrieved_at"][:10] > old["retrieved_at"][:10]:
        issue["newest_download"] = "OF312-PDF"
    trace["cases"]["AREA-OF312"] = [issue]

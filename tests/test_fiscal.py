"""Public tax index changes must not silently affect the reviewed rate table."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.ingestion import fetch, fiscal

URL = "https://ajuntament.barcelona.cat/hisenda/sites/default/files/normativa/2027-01/3.12.pdf"
INDEX = f'<a href="{URL}">3.12 Taxes per l&#039;estacionament regulat de vehicles</a>'.encode()
PDF = b"%PDF-1.6\nTest\n%%EOF"


class TaxWatchTests(TestCase):
    def setUp(self):
        raw = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(fetch, "RAW", raw))

    def test_only_exact_link_and_complete_pdf_are_accepted(self):
        for body in (INDEX * 2, INDEX.replace(b"ajuntament", b"elsewhere"), b"<html>"):
            with patch.object(fetch, "download", return_value=body) as read:
                self.assertEqual(fiscal.collect(), {"status": "unavailable"})
                read.assert_called_once()
        for result in (b"%PDF-", b"html", subprocess.CalledProcessError(22, "curl")):
            with patch.object(fetch, "download", side_effect=[INDEX, result]):
                self.assertEqual(fiscal.collect(), {"status": "unavailable"})
        with self.assertRaises(ValueError):
            fetch.download(URL + "?profile=1", "pdf")

    def test_document_change_keeps_both_identities_and_never_approves(self):
        with patch.object(fetch, "download", side_effect=[INDEX, PDF]):
            candidate = fiscal.collect()
        self.assertEqual(candidate["status"], "changed")
        self.assertEqual(fetch.read_checked(candidate["source"]), PDF)
        trace = {"cases": {}, "sources": {}}
        fiscal.review(trace, candidate)
        [case] = trace["cases"]["AREA-OF312"]
        self.assertEqual(case["right"]["record_id"], URL)
        self.assertEqual(case["right"]["value"], fetch.digest(PDF))
        self.assertEqual(case["left"]["value"], candidate["reviewed"]["sha256"])
        self.assertEqual(case["status"], "pending_review")
        self.assertIsNone(case["newest_reference"])
        self.assertIsNone(case["newest_effective"])
        with (
            patch.object(fetch, "download", side_effect=[INDEX, PDF]),
            patch.object(fetch, "archive", return_value=candidate["reviewed"]["sha256"]),
        ):
            self.assertEqual(fiscal.collect()["status"], "match")

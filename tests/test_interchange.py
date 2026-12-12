"""AMB places remain independent of Barcelona tariffs and live observations."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from services.regional.interchange import DATA, interchange


class InterchangeTests(TestCase):
    def test_published_geometry_and_capacity_are_not_occupancy(self):
        source = interchange()
        self.assertIn("CC-BY 4.0 amb.cat", source["source"])
        self.assertTrue(source["conditions_url"].startswith("https://www.amb.cat/"))
        raw = json.loads(DATA.read_bytes())
        self.assertFalse(raw.get("exceededTransferLimit"))
        self.assertEqual(len({place["id"] for place in source["places"]}), 8)
        for place, feature in zip(source["places"], raw["features"], strict=True):
            self.assertEqual(place["id"], str(feature["id"]))
            self.assertEqual(place["kind"], "pr")
            self.assertEqual(feature["geometry"]["type"], "Point")
            lon, lat = place["coords"]
            self.assertTrue(1.8 < lon < 2.4 and 41.2 < lat < 41.6)
            self.assertGreater(place["capacity"], 0)
            self.assertFalse({"price", "cents", "available", "occupancy"} & place.keys())

    def test_modified_layer_is_not_activated(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "changed.json"
            path.write_bytes(DATA.read_bytes().replace(b"285", b"286"))
            with self.assertRaisesRegex(ValueError, "AMB"):
                interchange(path)

"""Reproduce the B04 comparison and simulate importing a pre-detector ledger."""

import json
import shutil
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from services.ingestion import curbs
from services.ingestion.fetch import ROOT, blob, digest, version
from services.ingestion.street_sources import STREET_PIN
from services.review.store import SEED_AREA, SEED_STREET, Ledger

BASE = ROOT / "Data/derived/BCN" / version()[:12]
STREET = next((BASE / "via").glob("*/evidencias.json"))


class AreaSignTests(TestCase):
    @classmethod
    def setUpClass(cls):
        source = json.loads(STREET.read_bytes())
        cls.sources = source["sources"]
        cls.obs = source["by_segment"]
        cls.props = {
            f["properties"]["ID_TRAM"]: f["properties"]
            for f in json.loads((BASE / "tramos.geojson").read_bytes())["features"]
        }

    def panels(self, uid):
        return curbs.area_signs(self.props[uid], self.obs[uid], self.sources)

    def test_controlled_classes_match_seed_and_original_where_available(self):
        raw = curbs.SIGN_PATH.read_bytes()
        self.assertEqual(digest(raw), curbs.SIGN_SHA)
        data = json.loads(raw)
        self.assertTrue(curbs.area_signs_ready(self.sources))
        seen = Counter()
        ids = set()
        groups = Counter()
        for uid, p in self.props.items():
            items = self.panels(uid)
            if not items:
                continue
            self.assertIn(p["TIPUS_TRAM"], {"VM", "AZL"})
            seen[p["TIPUS_TRAM"], all(r["matches"] for r in items)] += 1
            for r in items:
                ids.add(r["id"])
                groups[r["schedule_key"]] += 1
                self.assertLessEqual(r["distance_m"], 6)
                if r["matches"]:
                    self.assertFalse(r["obsolete"])
                    self.assertEqual(r["zone"], p["TIPUS_TRAM"])
                    self.assertTrue(r["legend_ca"] and r["legend"])
        self.assertEqual(
            seen, {("VM", True): 2561, ("VM", False): 687, ("AZL", True): 175, ("AZL", False): 262}
        )
        self.assertEqual((len(data["by_segment"]), len(ids), groups.total()), (3685, 4463, 5005))
        self.assertEqual((groups["22"], groups["split5"], groups["split6"]), (92, 142, 48))
        self.assertNotIn(b"Desc_Llegenda", raw)
        self.assertNotIn(b"laborables de dilluns", raw.lower())
        files = json.loads(STREET_PIN.read_bytes())["files"]
        if all(blob(files[k]["sha256"]).is_file() for k in ("B04", "B05", "BCN-TIP")):
            self.assertEqual(curbs.build_sign_index(), raw)

    def test_isolated_posts_special_days_mixed_uses_and_resident_only(self):
        self.assertEqual(self.panels("7"), [])
        self.assertEqual(self.panels("19"), [])
        self.assertFalse(
            any(
                s["code"].startswith("A-27")
                for post in self.obs["100"]["posts"]
                for s in post["signals"]
            )
        )
        self.assertEqual(self.panels("100")[0]["id"], "1723762")
        self.assertTrue(self.panels("100")[0]["matches"])
        self.assertEqual([r["matches"] for r in self.panels("84")], [True, False])
        self.assertEqual([r["matches"] for r in self.panels("196")], [False, True])
        self.assertIn("sábado", self.panels("196")[0]["legend"])
        self.assertIn("22", self.panels("6600")[0]["legend"])
        self.assertFalse(self.panels("6600")[0]["matches"])
        self.assertEqual(self.panels("6164")[0]["schedule_key"], "mixed")
        self.assertEqual(self.panels("1642")[0]["zone"], "VR")
        self.assertFalse(self.panels("1642")[0]["matches"])
        self.assertTrue(any(r["obsolete"] for r in self.panels("15771")))
        ordinary = self.panels("14")[0]
        self.assertEqual(ordinary["legend"], "Laborables de lunes a sábado 09–20 h")
        self.assertIn("8-20h", ordinary["label"])
        self.assertTrue(ordinary["matches"])
        self.assertFalse(self.panels("18040")[0]["matches"])
        self.assertIn("festius", self.panels("12563")[0]["legend_ca"])
        self.assertEqual([r["matches"] for r in self.panels("18737")], [False, True])

    def test_unpinned_or_ambiguous_evidence_is_never_an_agreement(self):
        p = self.props["14"]
        env = self.obs["14"]
        self.assertEqual(curbs.area_signs(p | {"TIPUS_TRAM": "VR"}, env, self.sources), [])
        for key in ("B01", "B02", "B04", "B05", "BCN-TIP"):
            changed = self.sources | {key: self.sources[key] | {"sha256": "changed"}}
            self.assertFalse(curbs.area_signs_ready(changed))
            sign = curbs.area_signs(p, env, changed)[0]
            self.assertIsNone(sign["legend"])
            self.assertFalse(sign["matches"])
            trace = {"sources": changed, "cases": {}}
            curbs._sign_warning(trace)
            self.assertEqual(trace["cases"]["AREA-SIGNS"][0]["right"]["source"], key)
        self.assertFalse(curbs.area_signs(p | {"horario1": "?"}, env, self.sources)[0]["matches"])
        post = env["posts"][0]
        for changed in ({"id": "new"}, {"label": "free text"}, {"code": "A-25b"}):
            modified = {"posts": [post | {"signals": [post["signals"][0] | changed]}]}
            result = curbs.area_signs(p, modified, self.sources)
            self.assertTrue(any(not r["matches"] for r in result))
            self.assertNotIn("free text", str(result))
        with (
            TemporaryDirectory() as tmp,
            patch.object(curbs, "SIGN_PATH", Path(tmp) / "extract.json"),
        ):
            self.assertFalse(curbs.area_signs_ready(self.sources))
            curbs.SIGN_PATH.write_text("{}")
            self.assertFalse(curbs.area_signs_ready(self.sources))

    def test_primary_pair_and_supports_remain_separate(self):
        with TemporaryDirectory() as root, closing(Ledger(Path(root) / "simulation.sqlite3")) as db:
            db.sync(BASE)
            detail = db.detail("BCN:5087:area_sign")
            self.assertFalse(detail["can_ask"])
            evidence = detail["history"][0]
            self.assertEqual(set(evidence["sources"]), {"B01", "B02", "B04", "B05", "BCN-TIP"})
            item = evidence["issue"]
            self.assertEqual(item["right"]["record_id"], "1682640")
            self.assertEqual(item["left"]["record_id"], "83")
            self.assertEqual(item["newest_reference"], "B02")
            self.assertIsNone(item["newest_effective"])
            self.assertEqual(
                [x["record_id"] for x in item["context"] if x["source"] == "B04"], ["2172957"]
            )
            db.sync(BASE)
            self.assertEqual(detail, db.detail(detail["id"]))

    def test_latest_pre_detector_snapshot_only_gets_missing_cases_once(self):
        self.assertEqual(digest(STREET.read_bytes()), SEED_STREET)
        for before_street in (True, False):
            with (
                self.subTest(before_street=before_street),
                TemporaryDirectory() as tmp,
                closing(Ledger(Path(tmp) / "simulation.sqlite3")) as db,
            ):
                root = Path(tmp) / "cut"
                root.mkdir()
                for name in ("tramos.geojson", "discrepancias.json", "metricas.json"):
                    shutil.copyfile(BASE / name, root / name)
                with (
                    patch.object(curbs, "area_signs", return_value=[]),
                    patch("services.ingestion.area.map_check", return_value=None),
                ):
                    db.sync(root if before_street else BASE)
                source = json.loads(db.db.execute("SELECT sources FROM snapshots").fetchone()[0])
                source.pop("BCN-TIP", None)
                source.pop("AREA-MAP", None)
                db.db.execute("UPDATE snapshots SET sources=?", (json.dumps(source),))
                db.db.commit()
                prior = dict(db.db.execute("SELECT * FROM snapshots").fetchone())
                self.assertEqual(prior["digest"], SEED_AREA)
                preserved = db.detail("BCN:8999:dum_text")
                bad = root / "via" / "test" / "evidencias.json"
                bad.parent.mkdir(parents=True)
                bad.write_bytes(STREET.read_bytes() + b" ")
                with self.assertRaises(ValueError):
                    db.sync(root)
                self.assertFalse(any(c["category"] == "area_sign" for c in db.queue()))
                db.sync(BASE)
                self.assertEqual(sum(c["category"] == "area_sign" for c in db.queue()), 1027)
                plan = db.detail("BCN:19:area_map")
                self.assertIn("AREA-MAP", plan["history"][0]["sources"])
                self.assertNotIn(plan["id"], db.holds("19", version()))
                key = "BCN:14:area_sign"
                row = db.detail(key)
                note = row["history"][0]
                self.assertEqual(note["issue"]["right"]["source"], "BCN-TIP")
                self.assertIn("BCN-TIP", note["sources"])
                db.moderate(key, row["revision"], "take")
                db.moderate(key, db.detail(key)["revision"], "archive", "uncertain")
                archived = db.detail(key)
                db.sync(BASE)
                self.assertEqual(db.detail(key), archived)
                self.assertEqual(db.detail(plan["id"]), plan)
                self.assertIn(key, db.holds("14", version()))
                self.assertEqual(db.detail("BCN:8999:dum_text"), preserved)
                self.assertEqual(dict(db.db.execute("SELECT * FROM snapshots").fetchone()), prior)

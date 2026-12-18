"""Regression for mixed-version page 42 and all ocean views; no network access."""
import io
from pathlib import Path
import unittest
import zipfile
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from live_engine._core.grid import FIELDS
from live_engine._core.render import VISIBLE,kmz_bytes
from live_engine._core.store import manifest,read_field
from live_engine.marine_catalog import OCEAN_FIELDS
from live_engine.frontend_payload import build
ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"data/demo/marine"
MODE="Synthetic ocean regression demo (not observations)"
class RepairTests(unittest.TestCase):
    def test_catalog_registry_and_render(self):
        for k in OCEAN_FIELDS:
            with self.subTest(key=k):
                self.assertIn(k,FIELDS);self.assertIn(k,VISIBLE)
    def test_missing_registry_graceful(self):
        with patch.dict(FIELDS,clear=True):
            a=AppTest.from_file(str(ROOT/"pages/42_Live_Ocean_Surface_Temperature.py")).run(timeout=45)
            self.assertFalse(a.exception)
            self.assertIn("Missing layer definitions",a.error[0].value)
    def test_demo_manifest_and_kmz(self):
        m=manifest(DEMO)
        self.assertEqual(m["kind"],"synthetic")
        self.assertEqual(set(m["layers"]),set(OCEAN_FIELDS))
        for k in OCEAN_FIELDS:
            with self.subTest(key=k):
                s=read_field(DEMO,k,m)
                self.assertEqual(s.meta["kind"],"synthetic")
                self.assertEqual(build({k:s})["fields"][k]["units"],s.meta["units"])
                with zipfile.ZipFile(io.BytesIO(kmz_bytes(s))) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn("doc.kml",z.namelist())
    def test_ocean_pages(self):
        for i in range(42,53):
            p=next((ROOT/"pages").glob(f"{i}_*.py"))
            with self.subTest(page=p.name):
                # Latest store may have no marine data. It must not raise KeyError.
                a=AppTest.from_file(str(p)).run(timeout=45)
                self.assertFalse(a.exception)
                self.assertTrue(a.title)
                a.radio[0].set_value(MODE).run(timeout=45)
                self.assertFalse(a.exception)
                self.assertFalse(a.error)
                self.assertTrue(any("SYNTHETIC" in w.value for w in a.warning))
                if i==42:self.assertEqual(a.metric[0].value,"°C")
                if i==52:self.assertEqual(a.metric[0].value,"16/16")
    def test_legacy_wind(self):
        p=next((ROOT/"pages").glob("23_*.py"))
        a=AppTest.from_file(str(p)).run(timeout=45)
        self.assertFalse(a.exception)
        self.assertFalse(a.error)
        self.assertTrue(a.title)
if __name__=="__main__":unittest.main()

"""Offline regression for page 73 and pages 60–72."""
import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from live_engine import hydro_ui as U,hydro_catalog as H,hydro_basin as B
from live_engine._core.grid import FIELDS
from live_engine._core.render import VISIBLE,kmz_bytes
from live_engine._core.store import manifest,read_field
ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"data/demo/hydro"
ARCHIVE=ROOT/"data/hydro/archived_noaa"
class HydroRepair(unittest.TestCase):
    def status(self):
        a=AppTest.from_file(str(ROOT/"pages/73_Hydrological_Data_Status.py")).run(timeout=45)
        self.assertFalse(a.exception); self.assertFalse(a.error)
        self.assertTrue(a.title);return a
    def test_status_no_data(self):
        with tempfile.TemporaryDirectory() as d,patch.object(U,"ROOT",Path(d)):
            a=self.status()
            self.assertEqual(len(a.dataframe[0].value),4)
            self.assertTrue((a.dataframe[0].value["Hydrology layer entries"]==0).all())
            self.assertTrue(a.info)
    def test_status_corrupted_manifest(self):
        with tempfile.TemporaryDirectory() as d,patch.object(U,"ROOT",Path(d)):
            broken=Path(d)/"data/hydro/latest_model/manifest.json";broken.parent.mkdir(parents=True);broken.write_text("{invalid")
            a=self.status()
            self.assertTrue(a.warning)
            self.assertIn("Invalid/unreadable manifest",list(a.dataframe[0].value["Status"]))
    def test_data_registry_and_exports(self):
        m=manifest(DEMO)
        self.assertEqual(m["kind"],"synthetic")
        self.assertEqual(set(m["layers"]),set(H.HYDRO_FIELDS))
        for k in H.HYDRO_FIELDS:
            self.assertIn(k,FIELDS);self.assertIn(k,VISIBLE)
            s=read_field(DEMO,k,m)
            with zipfile.ZipFile(io.BytesIO(kmz_bytes(s))) as z:
                self.assertIsNone(z.testzip());self.assertIn("doc.kml",z.namelist())
        s=read_field(ARCHIVE,"hydro_precip_rate")
        self.assertEqual(s.meta["kind"],"model")
        self.assertEqual(B.load(DEMO)["kind"],"synthetic")
    def test_status_with_data(self):
        a=self.status()
        counts=a.dataframe[0].value
        self.assertEqual(int(counts.loc[counts["Archive"]==U.DEMO,"Hydrology layer entries"].iloc[0]),11)
        self.assertEqual(int(counts.loc[counts["Archive"]==U.LOCAL,"Hydrology layer entries"].iloc[0]),1)
    def test_pages(self):
        for i in range(60,73):
            p=next((ROOT/"pages").glob(f"{i}_*.py"))
            with self.subTest(page=p.name):
                a=AppTest.from_file(str(p)).run(timeout=45)
                self.assertFalse(a.exception);self.assertFalse(a.error)
                if i<=71:
                    a.radio[0].set_value(U.DEMO).run(timeout=45)
                else:
                    a.radio[0].set_value("Synthetic geometry demonstration").run(timeout=45)
                self.assertFalse(a.exception);self.assertFalse(a.error);self.assertTrue(a.warning);self.assertTrue(a.metric)
    def test_wind_compatible(self):
        a=AppTest.from_file(str(next((ROOT/"pages").glob("23_*.py")))).run(timeout=45)
        self.assertFalse(a.exception);self.assertFalse(a.error);self.assertTrue(a.title)
if __name__=="__main__":unittest.main()

import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
class HydroPages(unittest.TestCase):
    def test_precip_real(self):
        a=AppTest.from_file(str(ROOT/"pages/61_Global_Precipitation.py")).run(timeout=45)
        self.assertFalse(a.error);self.assertFalse(a.exception);self.assertTrue(a.metric)
    def test_demo_flood(self):
        a=AppTest.from_file(str(ROOT/"pages/66_Flood_Inundation.py")).run(timeout=45)
        a.radio[0].set_value("Synthetic hydrology regression demo").run(timeout=45)
        self.assertFalse(a.error);self.assertFalse(a.exception);self.assertTrue(a.warning)
    def test_basin_demo(self):
        a=AppTest.from_file(str(ROOT/"pages/72_Global_River_Basins.py")).run(timeout=45)
        a.radio[0].set_value("Synthetic geometry demonstration").run(timeout=45)
        self.assertFalse(a.error);self.assertFalse(a.exception);self.assertEqual(a.metric[0].value,"2")
if __name__=="__main__":unittest.main()

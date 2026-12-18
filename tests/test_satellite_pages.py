import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
class SatellitePages(unittest.TestCase):
    def test_globe(self):
        a=AppTest.from_file(str(ROOT/"pages/75_Satellite_True_Color.py")).run(timeout=45)
        self.assertFalse(a.exception);self.assertFalse(a.error)
        a.radio[1].set_value("CPU-rendered globe").run(timeout=45)
        self.assertFalse(a.exception);self.assertFalse(a.error);self.assertTrue(a.slider)
    def test_orbit(self):
        a=AppTest.from_file(str(ROOT/"pages/89_Satellite_Orbit.py")).run(timeout=45)
        self.assertFalse(a.exception);self.assertTrue(a.dataframe)
    def test_status(self):
        a=AppTest.from_file(str(ROOT/"pages/90_Satellite_Data_Status.py")).run(timeout=45)
        self.assertFalse(a.exception);self.assertTrue(a.dataframe)
if __name__=="__main__":unittest.main()

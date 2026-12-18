import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
class Pages(unittest.TestCase):
    def test_forecast_demo(self):
        a=AppTest.from_file(str(ROOT/"pages/54_Wind_Forecast_Timeline.py")).run(timeout=45)
        a.radio[0].set_value("Synthetic regression timelines").run(timeout=45)
        self.assertFalse(a.exception);self.assertFalse(a.error);self.assertTrue(a.warning)
        self.assertEqual(a.metric[0].value,"6")
        a.radio[1].set_value("Point time series").run(timeout=45)
        self.assertFalse(a.error);self.assertFalse(a.exception)
    def test_ocean_demo(self):
        a=AppTest.from_file(str(ROOT/"pages/58_Ocean_Daily_Timeline.py")).run(timeout=45)
        a.radio[0].set_value("Synthetic regression timelines").run(timeout=45)
        self.assertFalse(a.error);self.assertFalse(a.exception);self.assertEqual(a.metric[0].value,"5")
    def test_history(self):
        a=AppTest.from_file(str(ROOT/"pages/57_Historical_Weather_Playback.py")).run(timeout=45)
        self.assertFalse(a.error);self.assertFalse(a.exception);self.assertTrue(a.info)
if __name__=="__main__":unittest.main()

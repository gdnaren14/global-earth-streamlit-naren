import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
class TestCamsPages(unittest.TestCase):
    def test_ozone_demo(self):
        a=AppTest.from_file(str(ROOT/"pages/35_Live_Ozone_Column.py")).run(timeout=30)
        a.radio[0].set_value("Synthetic CAMS regression demo (not observations)").run(timeout=30)
        self.assertFalse(a.exception);self.assertFalse(a.error)
        self.assertTrue(any("SYNTHETIC" in w.value for w in a.warning))
        self.assertTrue(any(m.value=="mg/m²" for m in a.metric))
    def test_status_demo(self):
        a=AppTest.from_file(str(ROOT/"pages/40_CAMS_Data_Status.py")).run(timeout=30)
        a.radio[0].set_value("Synthetic CAMS regression demo (not observations)").run(timeout=30)
        self.assertFalse(a.exception);self.assertFalse(a.error)
        self.assertEqual(a.metric[0].value,"7/7")
if __name__=="__main__":unittest.main()

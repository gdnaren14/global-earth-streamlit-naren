import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
MODE="Synthetic ocean regression demo (not observations)"
class TestMarinePages(unittest.TestCase):
    def choose(self,name):
        a=AppTest.from_file(str(ROOT/"pages"/name)).run(timeout=45)
        a.radio[0].set_value(MODE).run(timeout=45)
        self.assertFalse(a.exception);self.assertFalse(a.error)
        self.assertTrue(any("SYNTHETIC" in w.value for w in a.warning))
        return a
    def test_surface(self):self.assertTrue(any(m.value=="°C" for m in self.choose("42_Live_Ocean_Surface_Temperature.py").metric))
    def test_profile(self):self.assertTrue(len(self.choose("48_Live_Ocean_Temperature_Profile.py").dataframe))
    def test_status(self):self.assertEqual(self.choose("52_Marine_Data_Status.py").metric[0].value,"16/16")
    def test_current_animation(self):self.assertTrue(any(r.value=="Animated globe" for r in self.choose("45_Live_Ocean_Current_Animation.py").radio))
if __name__=="__main__":unittest.main()

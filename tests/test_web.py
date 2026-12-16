import unittest,os,tempfile
from pathlib import Path
from unittest.mock import patch
try:from streamlit.testing.v1 import AppTest
except ImportError:AppTest=None
ROOT=Path(__file__).resolve().parents[1]
@unittest.skipIf(AppTest is None,"Streamlit not installed (engine-only package)")
class Web(unittest.TestCase):
    def test_bundled_real_and_unavailable(self):
        with patch.dict(os.environ,{"LIVE_B_DATA":"/nonexistent-live-b-store","LIVE_B_MANIFEST_URL":""}):
            a=AppTest.from_file(str(ROOT/"live_b_app.py"),default_timeout=45).run()
            self.assertEqual(len(a.exception),0)
            a.radio[0].set_value("Bundled NOAA historical sample").run()
            for k in ["wind","temperature","wave"]:
                a.selectbox[0].set_value(k).run()
                self.assertEqual(len(a.exception),0)
                self.assertEqual(len(a.metric),4)
            for k in ["pm25","pm10"]:
                a.selectbox[0].set_value(k).run()
                self.assertTrue(any("unavailable" in w.value for w in a.warning))
                self.assertEqual(len(a.exception),0)
    def test_synthetic_pm_and_canvas(self):
        a=AppTest.from_file(str(ROOT/"live_b_app.py"),default_timeout=45).run()
        a.radio[0].set_value("Synthetic test fixtures").run()
        for k in ["pm25","pm10"]:
            a.selectbox[0].set_value(k).run()
            self.assertEqual(len(a.exception),0)
            self.assertTrue(any("SYNTHETIC" in x.value for x in a.warning))
        a.selectbox[0].set_value("wind").run()
        next(c for c in a.checkbox if "Animate" in c.label).set_value(True).run()
        self.assertEqual(len(a.exception),0)

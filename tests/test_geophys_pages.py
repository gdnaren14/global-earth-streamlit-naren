import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
def run(name):
    a=AppTest.from_file(str(ROOT/"pages"/(name+".py"))).run(timeout=45)
    assert not a.exception, a.exception
    assert not a.error, a.error
    return a
class GeophysPages(unittest.TestCase):
    def test_earthquakes_archive(self):
        a=run("92_Global_Earthquakes")
        self.assertTrue(any("1951" in m.value for m in a.metric))
    def test_gravity_globe(self):
        a=run("99_Normal_Gravity")
        a.radio[0].set_value("CPU-rendered globe").run(timeout=45)
        self.assertFalse(a.exception)
        self.assertTrue(any("Nearest native value" in m.value for m in a.markdown))
    def test_tec_unavailable(self):
        a=run("103_Ionospheric_TEC")
        self.assertTrue(any("No verified numerical frame" in m.value for m in a.warning))
        self.assertTrue(any("4,466" in m.value for m in a.info))
    def test_volcano_filter(self):
        a=run("95_Holocene_Volcanoes")
        a.text_input[0].set_value("Krakatau").run(timeout=45)
        self.assertFalse(a.exception)
        self.assertEqual(a.metric[0].value,"1")
    def test_hypothetical_ts_warning(self):
        a=run("97_Tsunami_Propagation_Theory")
        self.assertTrue(any("no real earthquake" in m.value for m in a.warning))
    def test_magnetic_declination_control(self):
        a=run("98_Magnetic_Field_WMM2025")
        a.selectbox[0].set_value("declination (°)").run(timeout=45)
        self.assertFalse(a.exception)
    def test_solar_mag_control(self):
        a=run("102_Solar_Wind")
        a.radio[0].set_value("mag").run(timeout=45)
        self.assertFalse(a.exception)
        self.assertEqual(a.radio[0].value,"mag")
        self.assertEqual(a.selectbox[0].options,["Interplanetary total field","IMF Bz (GSM)"])
if __name__=="__main__":unittest.main()

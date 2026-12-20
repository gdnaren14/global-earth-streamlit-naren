"""Run after installing Streamlit and Plotly; tests six additive pages."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from streamlit.testing.v1 import AppTest
def main():
    names=["149_NASA_OMNI.py","150_OMNI_Solar_Wind.py","151_OMNI_Magnetic_Field.py",
           "152_OMNI_Plasma.py","153_OMNI_Geomagnetic_Indices.py","154_OMNI_Data_Status.py"]
    for name in names:
        a=AppTest.from_file(str(ROOT/"pages"/name),default_timeout=45).run()
        assert not a.exception, (name,a.exception)
        print(name,"PASS")
        if not name.startswith("154"):
            a.selectbox[0].select_index(1).run()
            assert not a.exception,a.exception
            assert a.multiselect and a.multiselect[0].options, name
            print("2026 archive switch and parameters PASS")
if __name__=="__main__":main()

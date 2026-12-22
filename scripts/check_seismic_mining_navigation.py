"""Test auto-discovery using an isolated repository copy and an empty deployment."""
import runpy,tempfile,shutil,sys
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import streamlit as st
ROOT=Path(__file__).resolve().parents[1]
def main():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        shutil.copyfile(ROOT/"app.py",root/"app.py")
        shutil.copytree(ROOT/"pages",root/"pages")
        old=root/"pages/239_STA_LTA_Event_Detection.py"
        if old.exists():old.rename(root/"pages/239_Advanced_STA_LTA_Event_Detection.py")
        for n in ["live_engine","data","google_earth"]:
            (root/n).symlink_to(ROOT/n,target_is_directory=True)
        # Test actual root navigation and one page switch.
        a=AppTest.from_file(str(root/"app.py"),default_timeout=60).run()
        assert not a.exception,a.exception
        assert any(m.label=="Registered seismic pages" and m.value=="138" for m in a.metric)
        a.switch_page("pages/324_Integrated_Mining_Seismic_Investigation.py").run()
        assert not a.exception,a.exception
        print("PASS root app: 138 registered seismic pages; opened 324")
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);shutil.copyfile(ROOT/"app.py",root/"app.py")
        # Wrap actual navigation to inspect groups while AppTest runs.
        actual=st.navigation;groups=[]
        def nav(pages,*args,**kwargs):
            groups.append(pages)
            return actual(pages,*args,**kwargs)
        with patch.object(st,"navigation",nav):
            a=AppTest.from_file(str(root/"app.py"),default_timeout=60).run()
        assert not a.exception,a.exception
        assert any(m.label=="Registered seismic pages" and m.value=="0" for m in a.metric)
        assert "Earthquake & Seismic Monitoring" in groups[0]
        assert len(groups[0]["Earthquake & Seismic Monitoring"])==1
        assert groups[0]["Earthquake & Seismic Monitoring"][0].title=="Seismic setup & data status"
        print("PASS empty deployment: setup page remains in seismic sidebar group")
if __name__=="__main__":main()

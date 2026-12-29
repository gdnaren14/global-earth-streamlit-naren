"""UI controls with real archived payloads supplied to mock network adapters."""
from pathlib import Path
import sys,logging,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
import streamlit as st
from streamlit.testing.v1 import AppTest
from live_engine.coastal_v10e import providers as p
logging.disable(logging.CRITICAL)
root=p.ROOT
def check(t):
    assert not t.exception,[x.message for x in t.exception]
    assert not t.error,[x.value for x in t.error]
    return t
def page(n):return check(AppTest.from_file(str(next((root/"pages").glob(f"{n}_*.py"))),default_timeout=60).run())
def button(t,name):return check(next(b for b in t.button if b.label==name).click().run())
t=page(426);check(t.radio[1].set_value("October–December").run());print("CH026 calendar period PASS",flush=True)
t=page(427);check(t.radio[0].set_value("Annual").run());print("CH027 transect period PASS",flush=True)
with patch.object(p,"forecast",return_value=p.read_snapshot("regional_moisture")[0]):
    t=button(page(428),"Fetch regional GFS model data")
    check(t.selectbox[0].set_value(t.selectbox[0].options[5]).run());print("CH028 regional fetch/time selector PASS",flush=True)
t=page(429);check(t.selectbox[0].set_value(t.selectbox[0].options[10]).run());print("CH029 water vapour valid hour PASS",flush=True)
with patch.object(p,"rain",return_value={"kind":"test archived ERA5 payload","interval":"daily","source":"saved archive","retrieved_utc":"fixture","series":[p.read_snapshot("global_rainfall")[0]["series"][0]]}):
    t=page(430);t=check(t.radio[0].set_value("Fetch archive").run());button(t,"Fetch daily ERA5");print("CH030 daily fetch control PASS",flush=True)
class Upload(io.BytesIO):
    name="imd_grid_template.csv"
with patch.object(st,"file_uploader",return_value=Upload((p.DATA/"templates/imd_grid_template.csv").read_bytes())):
    t=page(431);t=check(t.text_input[0].set_value("SYNTHETIC TEST only, not observed IMD").run());assert len(t.dataframe)>=1;print("CH031 upload control PASS",flush=True)
t=page(432);check(t.slider[0].set_value(10.).run());print("CH032 loss sensitivity PASS",flush=True)
t=page(433);check(t.radio[0].set_value("Archived coastal model sample").run());print("CH033 model forcing selection PASS",flush=True)
with patch.object(p,"forecast",side_effect=lambda *args,**kw:p.read_snapshot("coastal_marine" if kw.get("marine") else "coastal_weather")[0]):
    t=page(435);t=button(t,"Fetch coastal rainfall");button(t,"Fetch offshore marine forecast");print("CH035 both coastal fetch controls PASS",flush=True)
with patch.object(p,"rain",return_value=p.read_snapshot("global_rainfall")[0]):
    t=page(425);t=check(t.radio[0].set_value("Fetch historical calendar year").run());button(t,"Fetch calendar year");print("CH025 annual archive fetch PASS",flush=True)
print("10/10 interaction checks passed")

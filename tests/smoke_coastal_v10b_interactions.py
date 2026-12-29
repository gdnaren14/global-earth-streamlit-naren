"""Test the fetch workflows with deterministic test-only fixtures or archived real data."""
from pathlib import Path
import logging,sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest
from live_engine.coastal_v10b import engine as e
import pandas as pd
logging.disable(logging.CRITICAL)
root=Path(__file__).resolve().parents[1]
def run(n,button,setup=lambda t:t):
 path=next((root/"pages").glob(str(n)+"_*"))
 t=setup(AppTest.from_file(str(path),default_timeout=60).run())
 t=next(b for b in t.button if b.label==button).click().run()
 assert not t.exception,[x.message for x in t.exception]
 assert not t.error,[x.value for x in t.error]
 print(n,"PASS",flush=True)
def fake_weather(ext,var,hist):
 rows=[(f"2025-07-0{i}T00:00:00Z",y,x,y,x,float(i+j)) for i in (1,2,3) for j,(y,x) in enumerate([(12,74),(14,75),(16,76)])]
 return pd.DataFrame(rows,columns=["time","requested_lat","requested_lon","lat","lon","value"]),"fixture units","SYNTHETIC TEST FIXTURE","2025-07-03T00:00:00Z"
def fake_water(y,x):
 return dict(kind="marine",source="SYNTHETIC TEST FIXTURE",requested=[y,x],grid=[y,x],times=["2025-07-01T00:00:00Z","2025-07-01T01:00:00Z"],interval="hourly",series={"sea_level_height_msl":[.1,.2]},units={"sea_level_height_msl":"m"},retrieved="2025-07-01T00:00:00Z")
with patch.object(e,"weather_grid",side_effect=fake_weather):
 run(397,"Fetch / refresh provider data");run(399,"Fetch / refresh provider data")
with patch.object(e,"water_level",side_effect=fake_water):run(394,"Fetch / refresh provider data")
with patch.object(e,"wms",return_value=((e.DATA/"imerg_2025-08-15.png").read_bytes(),"ARCHIVE TEST")):
 run(391,"Fetch / refresh provider data",lambda t:t.radio[0].set_value("Fetch selected date from NASA GIBS").run())
from shapely.geometry import box
with patch.object(e,"fetch_basins",return_value=([({"HYBAS_ID":123},box(70,10,80,20))],"SYNTHETIC TEST FIXTURE")):
 run(389,"Fetch / refresh provider data",lambda t:t.checkbox[0].check().run())
# Real archived IBTrACS calculations.
run(395,"Analyze estimated coastline crossings")
print("6/6 interaction tests passed")

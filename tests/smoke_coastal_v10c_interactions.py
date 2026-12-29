"""Deterministic fetch control tests using saved real-provider response or test fixtures."""
from pathlib import Path
import sys,logging
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shapely.geometry import box
import pandas as pd
from live_engine.coastal_v10c import providers as p
logging.disable(logging.CRITICAL)
root=p.ROOT
def run(n,setup,button="Fetch provider data"):
    t=AppTest.from_file(str(next((root/"pages").glob(str(n)+"_*.py"))),default_timeout=60).run()
    t=setup(t)
    t=next(b for b in t.button if b.label==button).click().run()
    assert not t.exception,[x.message for x in t.exception];assert not t.error,[x.value for x in t.error]
    print(n,"PASS",flush=True)
with patch.object(p,"discharge",return_value=p.snapshot("discharge")[0]):
    run(401,lambda t:t.radio[0].set_value("Fetch live / current provider").run())
with patch.object(p,"discharge",return_value=p.snapshot("ensemble")[0]):
    run(406,lambda t:t.radio[0].set_value("Fetch live / current provider").run())
with patch.object(p,"basin_source",return_value=([({"HYBAS_ID":123},box(73,10,89,30))],"SYNTHETIC TEST")):
    run(402,lambda t:t.checkbox[0].check().run())
with patch.object(p,"rise",return_value=(pd.DataFrame({"provider_time":["2025-01-01"],"elevation_ft":[123.4]}),"SYNTHETIC TEST")):
    run(405,lambda t:t.radio[0].set_value("US Bureau of Reclamation RISE (item 508)").run())
with patch.object(p,"archive_rain",return_value=p.snapshot("rainfall")[0]):
    run(410,lambda t:t.radio[0].set_value("Fetch historical date range").run())
print("5/5 interaction tests passed")

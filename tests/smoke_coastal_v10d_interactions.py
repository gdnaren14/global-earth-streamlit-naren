from pathlib import Path
import sys,logging
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from live_engine.coastal_v10d import providers as p
logging.disable(logging.CRITICAL)
root=p.ROOT
def check(t):
    assert not t.exception,[x.message for x in t.exception]
    assert not t.error,[x.value for x in t.error]
    return t
def page(n):return check(AppTest.from_file(str(next((root/"pages").glob(f"{n}_*.py"))),default_timeout=60).run())
t=page(414);check(t.radio[0].set_value("Terminal type").run());print("414 terminal view PASS",flush=True)
t=page(416);check(t.slider[0].set_value(102.).run());print("416 curve slider PASS",flush=True)
with patch.object(p,"catalogue",return_value=p.read_snapshot("sar_catalogue")[0]):
    t=page(419);t=check(t.radio[0].set_value("Query NASA CMR").run());check(next(x for x in t.button if x.label=="Query NASA catalogue").click().run());print("419 catalogue fetch control PASS",flush=True)
with patch.object(p,"rain",return_value=p.rainfall_archive()[0]):
    t=page(422);t=check(t.radio[0].set_value("Fetch historical ERA5").run());check(next(x for x in t.button if x.label=="Fetch ERA5 archive").click().run());print("422 rainfall fetch control PASS",flush=True)
raw=(p.DATA/"archive/flood_2025-08-15.png").read_bytes()
with patch.object(p,"flood_image",return_value=(raw,dict(date="2025-08-15",bbox=[65,5,100,30],retrieved_utc="archived test response",source="NASA GIBS archive"))):
    t=page(423);check(next(x for x in t.button if x.label=="Fetch NASA flood image").click().run());print("423 imagery fetch control PASS",flush=True)
print("5/5 interaction checks passed")

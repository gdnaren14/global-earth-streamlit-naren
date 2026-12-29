"""Run page entry/render and fetch interactions with explicit deterministic fixtures."""
import sys,logging
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest
from live_engine.coastal_v10a import providers as p

logging.disable(logging.CRITICAL)
ROOT=Path(__file__).resolve().parents[1]
def fake(kind,points,variables,days=3,past=0,start=None,end=None):
    interval="daily" if kind in ("river","archive") else "hourly"
    n=3 if interval=="daily" else 48
    t=datetime(2025,6,1,0,tzinfo=timezone.utc)
    if kind=="archive":t=datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    ts=[(t+timedelta(hours=i*(24 if interval=="daily" else 1))).isoformat().replace("+00:00","Z") for i in range(n)]
    units={v:("mm" if v in ("precipitation","precipitation_sum","rain","showers") else "m³/s" if v=="river_discharge" else "fixture unit") for v in variables}
    return [dict(kind=kind,source="SYNTHETIC TEST FIXTURE",requested=list(x),grid=list(x),times=ts,interval=interval,series={v:[float(i%3+1) for i in range(n)] for v in variables},units=units,retrieved="2025-06-01T00:00:00Z",model="fixture") for x in points]
gdacs={"source":"SYNTHETIC TEST FIXTURE","retrieved":"2025-06-01T00:00:00Z","events":[dict(event_type="TC",lat=12.8,lon=74.3,title="Fixture storm",id="TEST",published="2025-06-01",alert="green",country="test")]}
def main():
    failed=[];initial=0;fetches=0
    with patch.object(p,"get_series",side_effect=fake),patch.object(p,"get_gdacs",return_value=gdacs):
        for path in sorted((ROOT/"pages").glob("*.py")):
            if not 370<=int(path.name.split("_")[0])<=387:continue
            try:
                at=AppTest.from_file(str(path),default_timeout=30).run()
                assert not at.exception,[e.message for e in at.exception];initial+=1
                btn=next((b for b in at.button if b.label=="Fetch / refresh provider data"),None)
                if btn:
                    at=btn.click().run();assert not at.exception,[e.message for e in at.exception]
                    assert not at.error,[e.value for e in at.error]
                    fetches+=1
                print(path.name,"PASS",("initial + fetch fixture" if btn else "initial"),flush=True)
            except Exception as e:failed.append((path.name,str(e)));print(path.name,"FAIL",str(e),flush=True)
    print(f"Streamlit entry tests: {initial}/18; fixture fetch interactions: {fetches}; failures: {len(failed)}")
    if failed:raise SystemExit(1)
if __name__=="__main__":main()

"""One shot snapshot publication. Run from repo root with python -m scripts.update_seismic_v10a."""
from datetime import datetime,timedelta
from live_engine.seismic_v10a.providers import fetch,save_json,LATEST,ROOT
from live_engine.seismic_v10a.core import UTC,REGION,select,density,timestamp
from live_engine.seismic_v10a.kml import make_kml
import os,tempfile

def main():
    failures=[]
    for feed in ("all_day","all_week","all_month"):
        try:
            snap=fetch(feed)
            time=timestamp(snap["provider_time"])
            now=datetime.now(UTC)
            if abs((now-time).total_seconds())>600:
                raise ValueError("Provider time is not fresh")
            save_json(LATEST/(feed+".json"),snap)
            if feed=="all_day":
                rows=select(snap["events"],REGION,150,time-timedelta(days=1),time,0)
                data=make_kml(rows,cells=density(rows),description=f"USGS rolling day feed, generated {snap['provider_time']}, within 150 km of {REGION}; M ≥ 0; not a forecast.")
                path=ROOT/"google_earth/seismic/live_karnataka.kml"
                path.parent.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
                    f.write(data);tmp=f.name
                os.replace(tmp,path)
            print(feed,"retrieved",len(snap["events"]))
        except Exception as e:
            failures.append(feed)
            print(feed,"FAILED",type(e).__name__,str(e)[:200])
    if failures: raise SystemExit("Update incomplete; last published snapshot remains in repository")

if __name__=="__main__": main()

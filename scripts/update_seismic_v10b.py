"""Fetch source-separated bounded catalogues and publish KML only for successful retrievals."""
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from live_engine.seismic_v10a.core import UTC,iso,density
from live_engine.seismic_v10a.kml import make_kml
from live_engine.seismic_v10a.providers import ROOT,save_json
from live_engine.seismic_v10b.catalogues import source_snapshot,save_snapshot,regional,LATEST
import os,tempfile
OUT=ROOT/"google_earth/seismic_v10b"
def atomic_bytes(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(data);name=f.name
    os.replace(name,path)
def retrieve(provider):
    try:
        data=source_snapshot(provider)
        obs=regional(data)
        kml=make_kml(obs,cells=density(obs),description=f"{provider} snapshot retrieved {data['retrieved_utc']}; 30-day 150 km region; bounded/incomplete source. Provider reports only; no ground motion or prediction.",title=provider+" regional reports")
        save_snapshot(data)
        atomic_bytes(OUT/(provider.lower()+"_events.kml"),kml)
        return {"provider":provider,"result":"retrieved","http_status":data["status"],"regional_count":len(obs),"retrieved_utc":data["retrieved_utc"],"possibly_limited":data["possibly_limited"]}
    except Exception as e:
        return {"provider":provider,"result":"failed; prior snapshot retained","error":type(e).__name__+": "+str(e)[:160]}
def main():
    with ThreadPoolExecutor(max_workers=3) as pool:statuses=list(pool.map(retrieve,["NCS","EMSC","GFZ"]))
    save_json(LATEST/"refresh_status.json",{"attempt_utc":iso(datetime.now(UTC)),"sources":statuses})
    print(statuses)
if __name__=="__main__":main()

"""Explicit refresh of bounded metadata/catalogue; optional historical waveform download.
No continuous waveform polling. Run from repository root: python -m scripts.fetch_seismic_v10d --reference-wave
"""
import argparse,json
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor
from live_engine.seismic_v10d.sources import ROOT, DATA, stations, event_query, query_params, request_wave,request_xml,stationxml
from live_engine.seismic_v10d.waveforms import geocsv,miniseed
from live_engine.seismic_v10a.providers import save_json
from live_engine.seismic_v10d.exports import kml_points

def record(name,rows,meta,key):
    if meta["http_status"]!=200:raise RuntimeError(f'{name} HTTP {meta["http_status"]}; archive not replaced')
    save_json(DATA/"snapshots"/(name+".json"),{"meta":meta,key:rows})
    if name in ("stations_global","stations_regional","usgs_regional","usgs_recent"):
        from tempfile import NamedTemporaryFile
        import os
        dest=ROOT/"google_earth/seismic_v10d"/(name+".kml");dest.parent.mkdir(parents=True,exist_ok=True)
        title={"stations_global":"IU station metadata subset","stations_regional":"Regional station metadata","usgs_regional":"Historical regional USGS catalogue","usgs_recent":"Rolling USGS 30-day catalogue"}[name]
        raw=kml_points(rows,title+" — "+meta["retrieved_utc"],key=="stations")
        with NamedTemporaryFile(dir=dest.parent,delete=False) as f:f.write(raw);tmp=f.name
        os.replace(tmp,dest)
    print(name,meta["http_status"],len(rows),flush=True)

def metadata(scope):
    rows,meta=stations(scope);record("stations_"+scope,rows,meta,"stations")

def events():
    rows,meta=event_query();record("usgs_regional",rows,meta,"events")

def recent():
    now=datetime.now(timezone.utc);rows,meta=event_query((now-timedelta(days=30)).isoformat(),now.isoformat())
    record("usgs_recent",rows,meta,"events")

def reference():
    p=query_params("IU","ANMO","00","BHZ","2025-01-01T00:00:00Z","2025-01-01T00:02:00Z")
    csv,cm=request_wave(p);mseed,mm=request_wave(p,"miniseed");xml,xm=request_xml(p)
    if any(m["http_status"]!=200 for m in (cm,mm,xm)):raise RuntimeError("Reference incomplete; previous reference not replaced")
    w=geocsv(csv);s=miniseed(mseed);x=stationxml(xml)
    folder=DATA/"snapshots"
    for name,data in (("anmo_historical.csv",csv),("anmo_historical.mseed",mseed),("anmo_station.xml",xml)):
        (folder/name).write_bytes(data)
    save_json(folder/"waveform_reference.json",dict(geocsv=cm,miniseed=mm,stationxml=xm,params=p,kind="historical provider waveform outside Karnataka"))
    print("reference",len(w["x"]),"GeoCSV samples",sum(len(t["x"]) for t in s),"MiniSEED samples",len(x),"channel rows",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--reference-wave",action="store_true");a.add_argument("--recent-only",action="store_true");args=a.parse_args()
    if args.recent_only:
        metadata("regional");recent();raise SystemExit(0)
    with ThreadPoolExecutor(max_workers=3) as ex:
        jobs=[ex.submit(metadata,s) for s in ("global","regional")]+[ex.submit(events),ex.submit(recent)]
        for f in jobs:f.result()
    if args.reference_wave:reference()

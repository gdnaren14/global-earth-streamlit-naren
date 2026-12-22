"""Bounded USGS public regional earthquake query and independently labelled prior archive."""
import base64
import hashlib
import json
import math
import os
import tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
import requests
from live_engine.seismic_v10j.evidence import utc,iso

ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/"data/seismic_v10k/fixtures"
LATEST=ROOT/"data/seismic_v10k/latest/usgs_snapshot.json"
ARCHIVE=ROOT/"data/seismic_v10d/snapshots/usgs_regional.json"
URL="https://earthquake.usgs.gov/fdsnws/event/1/query"
BOUNDS=(8.,19.,72.,81.)
LIMIT=2000
MAX_BODY=4_000_000

def now():return datetime.now(timezone.utc)

def query_params(end):
    if end.tzinfo is None:raise ValueError("UTC-aware end required")
    end=end.astimezone(timezone.utc).replace(microsecond=0)
    return dict(format="geojson",eventtype="earthquake",minlatitude=8,maxlatitude=19,minlongitude=72,maxlongitude=81,
                starttime=iso(end-timedelta(days=30)),endtime=iso(end),minmagnitude=0,limit=LIMIT,orderby="time",nodata=204)

def num(x,lo,hi):
    if isinstance(x,bool) or not isinstance(x,(float,int)) or not lo<=x<=hi or not math.isfinite(x):
        raise ValueError("Invalid numeric value")
    return float(x)
def txt(x, maxlen=300):
    if not isinstance(x,str) or len(x)>maxlen or any(ord(c)<32 for c in x):raise ValueError("Invalid text")
    return x
def millis(x):
    return iso(datetime.fromtimestamp(num(x,0,4.2e12)/1000,timezone.utc))
def sha(b):return hashlib.sha256(b).hexdigest()

def parse_geojson(body,params):
    if not isinstance(body,bytes) or len(body)>MAX_BODY:raise ValueError("Provider body size exceeds cap")
    try:
        obj=json.loads(body)
        if not isinstance(obj,dict) or obj.get("type")!="FeatureCollection":raise ValueError("Not GeoJSON FeatureCollection")
        features=obj["features"];meta=obj["metadata"]
        if not isinstance(features,list) or len(features)>LIMIT or not isinstance(meta,dict) or ("count" in meta and (type(meta["count"]) is not int or meta["count"]!=len(features))):
            raise ValueError("Invalid or excessive feature count")
        if meta.get("status",200)!=200:raise ValueError("Unexpected metadata status")
        generated=millis(meta["generated"])
        events=[];ids=set()
        for f in features:
            if f.get("type")!="Feature" or f["geometry"]["type"]!="Point":raise ValueError("Invalid feature")
            p=f["properties"];co=f["geometry"]["coordinates"]
            if len(co)!=3:raise ValueError("Invalid coordinates")
            lon,lat,depth=(num(co[0],-180,180),num(co[1],-90,90),num(co[2],-30,800))
            if not (BOUNDS[0]<=lat<=BOUNDS[1] and BOUNDS[2]<=lon<=BOUNDS[3]):raise ValueError("Provider event outside requested bounds")
            t=millis(p["time"])
            if not utc(params["starttime"])<=utc(t)<=utc(params["endtime"]):raise ValueError("Provider event outside requested time range")
            event_id=txt(f["id"],100)
            if not event_id or event_id in ids:raise ValueError("Missing or duplicate event identifier")
            ids.add(event_id)
            if p.get("type")!="earthquake":raise ValueError("Unexpected event type")
            m=p.get("mag")
            if m is not None and num(m,0,10)<0:raise ValueError("Invalid magnitude")
            events.append(dict(id=event_id,source="USGS catalogue",time_utc=t,updated_utc=millis(p["updated"]),lat=lat,lon=lon,depth_km=depth,
                mag=None if m is None else float(m),mag_type=txt(p.get("magType") or "unspecified",50),place=txt(p.get("place") or "",300),
                status=txt(p.get("status") or "unspecified",50),reported_type="earthquake"))
        return events,generated
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError) as e:raise ValueError("Malformed provider response") from e

def make_snapshot(body,status,params,retrieved):
    if params!=query_params(utc(params["endtime"])):raise ValueError("Unexpected query parameters")
    if status==204 and body==b"": rows,generated=[],None
    elif status==200: rows,generated=parse_geojson(body,params)
    else:raise ValueError("Unexpected response status/body")
    if retrieved.tzinfo is None:raise ValueError("Time zone required")
    # Raw bytes retained so digest can be rechecked without canonicalization.
    return dict(schema="seismic-v10k-usgs-1",source_url=URL,params=dict(params),http_status=status,retrieved_utc=iso(retrieved),
                provider_generated_utc=generated,raw_sha256=sha(body),raw_base64=base64.b64encode(body).decode("ascii"),
                truncated_or_at_limit=len(rows)>=LIMIT,events=rows)

def validate_snapshot(s):
    if not isinstance(s,dict) or s.get("schema")!="seismic-v10k-usgs-1" or s.get("source_url")!=URL:raise ValueError("Invalid snapshot schema")
    try:
        b64=s["raw_base64"]
        if not isinstance(b64,str) or len(b64)>4*((MAX_BODY+2)//3):raise ValueError("Invalid raw body size")
        body=base64.b64decode(b64,validate=True)
        expected=make_snapshot(body,s["http_status"],s["params"],utc(s["retrieved_utc"]))
        if expected!=s:raise ValueError("Snapshot hash or derived metadata mismatch")
        return expected
    except (KeyError,TypeError,AttributeError,OverflowError) as e:raise ValueError("Invalid snapshot") from e

def fetch(session=None,end=None):
    params=query_params(end or now())
    client=session or requests
    with client.get(URL,params=params,headers={"User-Agent":"GlobalEarthDigitalTwin/SEISMIC-V1.0K regional research","Accept":"application/json"},timeout=(8,30),allow_redirects=False,stream=True) as r:
        if r.status_code not in (200,204):raise ValueError(f"Provider HTTP {r.status_code}")
        data=bytearray()
        for chunk in r.iter_content(chunk_size=65536):
            data.extend(chunk)
            if len(data)>MAX_BODY:raise ValueError("Provider body exceeds cap")
        return make_snapshot(bytes(data),r.status_code,params,now())

def read_latest(path=LATEST):
    p=Path(path)
    if not p.exists():return None
    if p.stat().st_size>10_000_000:raise ValueError("Snapshot exceeds size cap")
    return validate_snapshot(json.loads(p.read_bytes()))

def atomic_write(path,data):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=p.parent,prefix="tmp-")
    try:
        with os.fdopen(fd,"wb") as f:f.write(data)
        os.replace(name,p)
    finally:
        if os.path.exists(name):os.unlink(name)

def publish(snapshot,path=LATEST):
    v=validate_snapshot(snapshot)
    atomic_write(path,(json.dumps(v,indent=2,allow_nan=False)+"\n").encode())

def archive():
    old=json.loads(ARCHIVE.read_text())
    return old["meta"],old["events"]

def age_hours(s,at=None):
    return ((at or now())-utc(s["retrieved_utc"])).total_seconds()/3600

def freshness(s,at=None):
    if s is None:return "No V1.0K provider snapshot"
    age=age_hours(s,at)
    if age<0:return "Clock disagreement — timestamp in future"
    if age>12:return "Stale — retrieval older than 12 hours"
    return "Fetched within 12 hours — not a continuous live feed"

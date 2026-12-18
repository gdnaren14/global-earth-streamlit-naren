"""Validated single-cycle ADS requests for all seven single-level fields."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json
from .cams_catalog import SPECIES,COMPOSITION_FIELDS,DATASET
from ._core.grid import iso,sha256
from ._core.store import atomic_bytes
ADS_API="https://ads.atmosphere.copernicus.eu/api"
MAX_DOWNLOAD=500*1024*1024

def single(v,key):
    if isinstance(v,list):
        if len(v)!=1:raise ValueError("Exactly one "+key+" required")
        v=v[0]
    if not isinstance(v,str):raise ValueError(key+" must be a string")
    return v

def build_request(date,time="00:00",lead=0,kind="forecast"):
    obj={"variable":[SPECIES[k].ads_name for k in COMPOSITION_FIELDS],
         "date":date,"time":time,"leadtime_hour":str(lead),"type":kind,"format":"grib"}
    return validate_request(obj)

def validate_request(obj):
    if not isinstance(obj,dict):raise ValueError("Expected ADS request object")
    # Strict single-level GRIB request; reject unknown options, including area, grid and model levels.
    required={"variable","date","time","leadtime_hour","type","format"}
    if set(obj)!=required:raise ValueError("Expected exactly keys: "+", ".join(sorted(required))+"; full world and no level subsetting")
    v=obj["variable"]
    expected={SPECIES[k].ads_name for k in COMPOSITION_FIELDS}
    if not isinstance(v,list) or any(not isinstance(x,str) for x in v) or len(v)!=len(expected) or set(v)!=expected:
        raise ValueError("Select exactly all seven distinct global composition variables")
    r={k:single(obj[k],k) for k in required-{"variable"}}
    date,time,lead,kind=r["date"],r["time"],r["leadtime_hour"],r["type"]
    try:run=datetime.strptime(date+"T"+time,"%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except ValueError:raise ValueError("Use YYYY-MM-DD and HH:MM UTC")
    if date!=run.strftime("%Y-%m-%d") or time!=run.strftime("%H:%M"):raise ValueError("Use canonical UTC date/time")
    if not lead.isascii() or not lead.isdecimal() or not 0<=int(lead)<=120:raise ValueError("Lead must be a string integer 0–120")
    if kind=="forecast":
        if time not in ("00:00","12:00"):raise ValueError("Forecast run must be 00 or 12 UTC")
    elif kind=="analysis":
        if time not in ("00:00","06:00","12:00","18:00") or int(lead)!=0:raise ValueError("Analysis requires synoptic UTC time and lead 0")
    else:raise ValueError("Type must be forecast or analysis")
    if r["format"]!="grib":raise ValueError("Only raw GRIB format supported")
    return {**r,"variable":[SPECIES[k].ads_name for k in COMPOSITION_FIELDS],"leadtime_hour":str(int(lead))}

def times(req):
    r=validate_request(req)
    run=datetime.strptime(r["date"]+"T"+r["time"],"%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return iso(run.isoformat()),iso((run+timedelta(hours=int(r["leadtime_hour"]))).isoformat())

def latest_request(now=None,lead=0,lag_hours=11):
    """Candidate only: allow for provider delay; never promise that the cycle exists."""
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or not 0<=lag_hours<=36:raise ValueError("Expected aware UTC time and lag 0–36 h")
    t=now.astimezone(timezone.utc)-timedelta(hours=lag_hours)
    cycle=t.replace(hour=(t.hour//12)*12,minute=0,second=0,microsecond=0)
    return build_request(cycle.strftime("%Y-%m-%d"),cycle.strftime("%H:%M"),lead)

def write_request(path,req):
    return atomic_bytes(path,(json.dumps(validate_request(req),indent=2)+"\n").encode())

def read_request(path):
    p=Path(path)
    if p.stat().st_size>100_000:raise ValueError("Request JSON exceeds limit")
    return validate_request(json.loads(p.read_text(encoding="utf-8")))

def retrieve(req,path,client=None):
    """Fetch into caller-owned staging path. Do not log token or request headers."""
    req=validate_request(req)
    if client is None:
        import cdsapi,os
        key=os.environ.get("ADS_API_TOKEN")
        client=cdsapi.Client(url=ADS_API,**({"key":key} if key else {}),quiet=True,debug=False,timeout=60)
    p=Path(path)
    client.retrieve(DATASET,req).download(str(p))
    if not p.exists() or not 8<=p.stat().st_size<=MAX_DOWNLOAD:raise ValueError("Empty/oversized CAMS download")
    with p.open("rb") as f:
        if f.read(4)!=b"GRIB":raise ValueError("Expected raw GRIB download, not HTML/NetCDF/ZIP")
    return {"bytes":p.stat().st_size,"sha256":sha256(p)}

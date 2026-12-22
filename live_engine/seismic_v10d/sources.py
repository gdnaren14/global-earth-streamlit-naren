"""Bounded, on-demand FDSN HTTP access. No continuous dataselect polling."""
from datetime import datetime, timezone, timedelta
import re, json
from defusedxml import ElementTree as ET
from pathlib import Path
import requests
from live_engine.seismic_v10a.core import number, iso
from live_engine.seismic_v10a.providers import parse_usgs
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/seismic_v10d"
FDSN="https://service.earthscope.org/fdsnws"
USGS="https://earthquake.usgs.gov/fdsnws/event/1/query"
UTC=timezone.utc
REGION=dict(minlatitude=8,maxlatitude=19,minlongitude=72,maxlongitude=81)
GLOBAL=dict(network="IU",starttime="2025-01-01")
MAX_BYTES=12_000_000

def utc(s):
    d=datetime.fromisoformat(str(s).replace("Z","+00:00"))
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)

def get(url,params,maximum=MAX_BYTES):
    if url not in (USGS,FDSN+"/station/1/query",FDSN+"/dataselect/1/query"):
        raise ValueError("Unsupported service")
    with requests.get(url,params=params,timeout=(8,35),stream=True,
                      headers={"User-Agent":"GlobalEarthDigitalTwin/1.0D (research)"}) as r:
        status=r.status_code
        meta={"source_url":r.url,"retrieved_utc":iso(datetime.now(UTC)),"http_status":status}
        if status == 204:
            return b"",meta
        r.raise_for_status()
        chunks=[];size=0
        for b in r.iter_content(chunk_size=65536):
            size+=len(b)
            if size>maximum:raise ValueError("Response exceeds bounded request size")
            chunks.append(b)
        return b"".join(chunks),meta

def station_rows(raw):
    if not raw:return []
    text=raw.decode("utf-8-sig")
    lines=text.splitlines()
    if not lines or not lines[0].lstrip().startswith("#Network"):raise ValueError("Not FDSN station text")
    rows=[]
    for line in lines[1:]:
        if not line.strip() or line.lstrip().startswith("#"):continue
        parts=[p.strip() for p in line.split("|")]
        if len(parts)!=8:raise ValueError("Invalid FDSN station row")
        net,sta,lat,lon,ele,site,start,end=parts
        y,x,e=map(number,(lat,lon,ele))
        if abs(y)>90 or abs(x)>180 or not net or not sta:raise ValueError("Invalid station metadata")
        if not start or (end and utc(end)<utc(start)):raise ValueError("Invalid station epoch")
        synthetic=net.upper()=="SY" or "synthetic" in site.lower()
        rows.append(dict(network=net,station=sta,lat=y,lon=x,elevation_m=e,site=site,
                         start_utc=iso(utc(start)),end_utc=iso(utc(end)) if end else "",
                         kind="synthetic-labelled" if synthetic else "provider metadata"))
    return rows

def stations(scope="regional"):
    if scope not in ("regional","global"):raise ValueError("Unknown station scope")
    raw,meta=get(FDSN+"/station/1/query",dict(REGION if scope=="regional" else GLOBAL,format="text",level="station"))
    return station_rows(raw),meta

def query_params(network,station,location,channel,start,end):
    net,sta,loc,ch=(str(x).strip().upper() for x in (network,station,location,channel))
    for name,val,pattern in (("network",net,r"[A-Z0-9]{1,2}"),("station",sta,r"[A-Z0-9]{1,5}"),
                             ("location",loc,r"[-]{2}|[A-Z0-9]{2}|"),("channel",ch,r"[A-Z0-9]{3}")):
        if not re.fullmatch(pattern,val):raise ValueError("Use one exact "+name+" code, no wildcards")
    a,b=utc(start),utc(end)
    if not timedelta(seconds=1)<=b-a<=timedelta(minutes=10):raise ValueError("Request 1–600 seconds")
    if b>datetime.now(UTC):raise ValueError("End time must not be in the future")
    return dict(network=net,station=sta,location=loc or "--",channel=ch,starttime=iso(a),endtime=iso(b))

def request_wave(params,fmt="geocsv"):
    if fmt not in ("geocsv","miniseed"):raise ValueError("Unsupported waveform format")
    p=query_params(*(params[k] for k in ("network","station","location","channel","starttime","endtime")))
    if fmt=="geocsv":p["format"]="geocsv"
    return get(FDSN+"/dataselect/1/query",p)

def request_xml(params):
    p=query_params(*(params[k] for k in ("network","station","location","channel","starttime","endtime")))
    return get(FDSN+"/station/1/query",dict(p,level="response",format="xml"))

def stationxml(raw):
    if not raw:return []
    if len(raw)>MAX_BYTES or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():raise ValueError("Unsafe/oversized XML")
    root=ET.fromstring(raw)
    if root.tag.split("}")[-1]!="FDSNStationXML":raise ValueError("Not StationXML")
    def val(e,path):
        n=e.find("/".join("{*}"+p for p in path.split("/")))
        return n.text.strip() if n is not None and n.text else None
    rows=[]
    for net in root.findall("{*}Network"):
        for sta in net.findall("{*}Station"):
            for ch in sta.findall("{*}Channel"):
                lat,lon=map(number,(val(ch,"Latitude"),val(ch,"Longitude")))
                if abs(lat)>90 or abs(lon)>180:raise ValueError("Invalid channel coordinate")
                sens=val(ch,"Response/InstrumentSensitivity/Value")
                sr=val(ch,"SampleRate")
                rows.append(dict(network=net.get("code"),station=sta.get("code"),location=ch.get("locationCode",""),
                      channel=ch.get("code"),start=ch.get("startDate"),end=ch.get("endDate"),
                      lat=lat,lon=lon,sample_rate_hz=number(sr) if sr else None,
                      sensor=val(ch,"Sensor/Description"),sensitivity=number(sens) if sens else None,
                      input_units=val(ch,"Response/InstrumentSensitivity/InputUnits/Name"),
                      output_units=val(ch,"Response/InstrumentSensitivity/OutputUnits/Name"),
                      response_stages=len(ch.findall("{*}Response/{*}Stage"))))
    return rows

def event_query(start="2015-01-01",end="2025-12-31",minimum=0):
    a,b=utc(start),utc(end)
    if not timedelta(0)<b-a<=timedelta(days=366*20):raise ValueError("Select up to 20 years")
    raw,meta=get(USGS,dict(REGION,format="geojson",eventtype="earthquake",starttime=iso(a),endtime=iso(b),
                           minmagnitude=number(minimum),limit=2000,orderby="time"))
    if not raw:return [],dict(meta,partial=False,invalid_rows=0)
    obj=json.loads(raw); rows,generated,skipped=parse_usgs(obj)
    return rows,dict(meta,provider_time=generated,partial=len(obj["features"])>=2000,invalid_rows=skipped)

def archive(name):
    return json.loads((DATA/"snapshots"/(name+".json")).read_text())

"""Provider adapters. Model samples never masquerade as gauges or warning status."""
from datetime import datetime,timezone,date,timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
import json,math,hashlib
import pandas as pd
from live_engine.coastal_v10a import providers as a
from live_engine.coastal_v10b import engine as b
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/coastal_v10c"
SITES={
 "Ganga near Varanasi":(25.30,83.01),"Brahmaputra near Guwahati":(26.19,91.73),
 "Amazon near Manaus":(-3.15,-59.90),"Mississippi near New Orleans":(29.95,-90.07),
 "Netravati near Mangaluru":(12.87,74.98),"Cauvery near Srirangapatna":(12.42,76.69),
 "Krishna near Almatti":(16.33,75.89),"Tungabhadra near Hospet":(15.28,76.36),
 "Godavari near Rajamahendravaram":(17.00,81.77),"Narmada near Bharuch":(21.69,72.98),
 "Mahanadi near Cuttack":(20.47,85.88),"Sabarmati near Ahmedabad":(23.03,72.58),
 "Kali near Karwar":(14.86,74.15),"Sharavathi near Honnavar":(14.27,74.47),
 "Aghanashini near Kumta":(14.53,74.37),"Bhadra near Bhadravati":(13.83,75.70),
 "Hemavathi near Gorur":(12.81,76.05),"Kabini near H D Kote":(12.04,76.30),
}
# Names specify approximate geographic lookup locations, not identified model river reaches.
KARNATAKA=[k for k in SITES if any(x in k for x in ("Mangaluru","Srirangapatna","Almatti","Hospet","Karwar","Honnavar","Kumta","Bhadravati","Gorur","Kote"))]
DEFAULT=list(SITES)[:8]
ENSEMBLE=["river_discharge","river_discharge_mean","river_discharge_median","river_discharge_p25","river_discharge_p75"]
FLOOD="https://flood-api.open-meteo.com/v1/flood"
def utcnow():return datetime.now(timezone.utc)
def parse_discharge(raw,points,variables,retrieved):
    items=raw if isinstance(raw,list) else [raw]
    if len(items)!=len(points):raise ValueError("Provider location count mismatch")
    result=[]
    for item,(label,lat,lon) in zip(items,points):
        s=a.parse_series(item,"river","daily",variables,(lat,lon))
        for k in variables:
            if s["units"][k] not in ("m³/s","m3/s","m^3/s"):raise ValueError("Unexpected discharge units")
            if any(v is not None and v<0 for v in s["series"][k]):raise ValueError("Negative modeled discharge")
        if set(ENSEMBLE)<=set(variables):
            for lo,md,hi in zip(*(s["series"][k] for k in ("river_discharge_p25","river_discharge_median","river_discharge_p75"))):
                if all(v is not None for v in (lo,md,hi)) and not lo<=md<=hi:raise ValueError("Inconsistent provider quantiles")
        s["label"]=label;s["retrieved"]=retrieved;s["source"]="Open-Meteo GloFAS modeled discharge (provider default model selection)"
        result.append(s)
    return result
def discharge(points,forecast_days=7,past_days=7,ensemble=False):
    if not 1<=len(points)<=12 or not 1<=forecast_days<=14 or not 0<=past_days<=14:raise ValueError("Limit 12 sites, 14 days each")
    points=[(str(n),*a.coords(y,x)) for n,y,x in points];vs=ENSEMBLE if ensemble else ["river_discharge"]
    if ensemble and past_days:raise ValueError("Ensemble request must be forecast only")
    p=dict(latitude=",".join(str(y) for _,y,_ in points),longitude=",".join(str(x) for _,_,x in points),
           daily=",".join(vs),forecast_days=forecast_days,past_days=past_days,timezone="GMT")
    url=FLOOD+"?"+urlencode(p)
    raw=json.loads(b.download(url,2_000_000))
    return dict(source=url,retrieved=utcnow().isoformat(),series=parse_discharge(raw,points,vs,utcnow().isoformat()),
      model="Provider default GloFAS seamless/forecast selection; not a certified gauge or direct EWDS issue-time product")
def snapshot(name="discharge"):
    if name not in ("discharge","ensemble","rainfall","surge"):raise ValueError("Unknown snapshot")
    for base in (DATA/"latest",DATA/"archive"):
        p=base/(name+".json")
        if not p.exists():continue
        payload=p.read_bytes()
        if base.name=="latest":
            manifest=base/"manifest.json"
            if not manifest.exists() or json.loads(manifest.read_text()).get(p.name)!=hashlib.sha256(payload).hexdigest():raise ValueError("Scheduled snapshot checksum mismatch or missing manifest")
        obj=json.loads(payload)
        return obj, "Scheduled snapshot" if base.name=="latest" else "Bundled provider archive"
    raise ValueError("No successful snapshot; fetch live or run refresh")
def rows(obj):
    result=[]
    for s in obj["series"]:
        for i,t in enumerate(s["times"]):
            row=dict(site=s["label"],valid_utc=t,requested_lat=s["requested"][0],requested_lon=s["requested"][1],
                     grid_lat=s["grid"][0],grid_lon=s["grid"][1],retrieved=s["retrieved"],source=s["source"])
            row.update({k:v[i] for k,v in s["series"].items()})
            result.append(row)
    return pd.DataFrame(result)
def basin_source(level=3):
    if level not in (3,6):raise ValueError("Only level 3 or 6 supported")
    url=f"https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev{level:02d}_v1c.zip"
    # Provider archive parsed in memory; no redistributing original source archives.
    return b.basin_zip(b.download(url,30_000_000)),url
def archive_rain(points,start,end):
    if len(points)>8:raise ValueError("Maximum 8 sites")
    ss=a.get_series("archive",[(y,x) for _,y,x in points],["precipitation_sum"],start=start,end=end)
    for (label,_,_),s in zip(points,ss):s["label"]=label
    return {"series":ss,"source":a.ENDPOINT["archive"],"retrieved":utcnow().isoformat(),"note":"ERA5 model reanalysis samples; not observed gauge rainfall or basin averages"}
def parse_rise(raw):
    """JSON API RISE published item 508; exact date/units/datum supplied as metadata."""
    if not isinstance(raw,dict):raise ValueError("Unexpected RISE response")
    items=raw.get("data") or raw.get("hydra:member")
    if not isinstance(items,list):raise ValueError("Missing RISE results")
    result=[]
    for x in items:
        p=x.get("attributes",x)
        stamp=p.get("dateTime")
        value=p.get("resultValue")
        if stamp is None or value is None:continue
        try:
            # Preserve timestamp and provider date label. Do not invent UTC for date-only observations.
            t=pd.Timestamp(stamp); v=float(value)
        except (ValueError,TypeError):continue
        if not math.isfinite(v):continue
        result.append(dict(provider_time=str(stamp),elevation_ft=v,site="Lake Powell, RISE item 508",
            source="US Bureau of Reclamation RISE",vertical_reference="RISE item 508 provider pool-elevation datum; verify metadata before comparing"))
    if not result:raise ValueError("No valid published elevation values")
    return pd.DataFrame(result).drop_duplicates().sort_values("provider_time")
def rise(start,end):
    start,end=date.fromisoformat(str(start)),date.fromisoformat(str(end))
    if start>=end or (end-start).days>60 or end>utcnow().date()+timedelta(days=1):raise ValueError("Choose valid interval <=60 days")
    url="https://data.usbr.gov/rise/api/result?"+urlencode({"itemId":508,"dateTime[after]":str(start),"dateTime[before]":str(end),"itemsPerPage":100})
    req=Request(url,headers={"Accept":"application/vnd.api+json","User-Agent":"GlobalEarthTwin research"})
    with urlopen(req,timeout=25) as r:payload=r.read(3_000_001)
    if len(payload)>3_000_000:raise ValueError("Oversized result")
    return parse_rise(json.loads(payload)),url

"""Bounded HTTPS access to documented public provider endpoints. No fabricated fallback."""
import math,json,re,xml.etree.ElementTree as ET
from datetime import datetime,date,timedelta,timezone
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from .coastline import coords

ENDPOINT={
 "weather":"https://api.open-meteo.com/v1/forecast",
 "marine":"https://marine-api.open-meteo.com/v1/marine",
 "river":"https://flood-api.open-meteo.com/v1/flood",
 "archive":"https://archive-api.open-meteo.com/v1/archive",
 "gdacs":"https://www.gdacs.org/xml/rss.xml",
}
SOURCE={
 "weather":"Open-Meteo • numerical weather model forecast",
 "marine":"Open-Meteo • marine model forecast",
 "river":"Open-Meteo / Copernicus GloFAS • modeled river discharge",
 "archive":"Open-Meteo • ERA5 historical reanalysis",
 "gdacs":"Global Disaster Alert and Coordination System (GDACS) • reported alerts",
}
VARIABLES={
 "weather":("precipitation","rain","showers","precipitation_probability","temperature_2m","relative_humidity_2m","wind_speed_10m","wind_gusts_10m","wind_direction_10m","pressure_msl","cloud_cover","soil_moisture_0_to_1cm","et0_fao_evapotranspiration"),
 "marine":("wave_height","wave_period","wave_direction","swell_wave_height","swell_wave_period","swell_wave_direction","sea_surface_temperature","ocean_current_velocity","ocean_current_direction"),
 "river":("river_discharge",),
 "archive":("precipitation_sum",),
}
# Forecast datetimes UTC; date-only data represent UTC calendar days.
def now():return datetime.now(timezone.utc)
def utc(value):
    if not isinstance(value,str):raise ValueError("Missing timestamp")
    t=datetime.fromisoformat(value.replace("Z","+00:00"))
    if t.tzinfo is None:t=t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc)
def finite_or_null(v):
    if v is None:return None
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):raise ValueError("Invalid numeric value")
    return float(v)
def fetch_bytes(provider,params=None):
    url=ENDPOINT[provider]+("?" + urlencode(params) if params else "")
    req=Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/COASTAL-V1.0A research","Accept":"application/json, application/rss+xml, application/xml"})
    with urlopen(req,timeout=25) as response:
        data=response.read(5_000_001)
        if len(data)>5_000_000:raise ValueError("Provider response too large")
    return data
def params(kind,points,variables,days=3,past=0,start=None,end=None):
    if kind not in VARIABLES or not variables or len(variables)>12 or not set(variables)<=set(VARIABLES[kind]):raise ValueError("Invalid provider or variables")
    if not 1<=len(points)<=30:raise ValueError("Choose 1–30 locations")
    if not 1<=days<=7 or not 0<=past<=7:raise ValueError("Invalid day range")
    points=[coords(y,x) for y,x in points]
    p={"latitude":",".join(str(y) for y,x in points),"longitude":",".join(str(x) for y,x in points)}
    interval="daily" if kind in ("river","archive") else "hourly"
    p[interval]=",".join(variables)
    if kind=="archive":
        a,b=date.fromisoformat(str(start)),date.fromisoformat(str(end))
        if a>b or (b-a).days>365 or b>now().date()-timedelta(days=7):raise ValueError("Historical interval ≤366 days; end at least 7 days in the past")
        p.update(start_date=str(a),end_date=str(b),models="era5",timezone="GMT")
    else:
        p.update(forecast_days=days,past_days=past)
        if kind!="river":p["timezone"]="GMT"
        if kind=="weather":p.update(wind_speed_unit="kmh",temperature_unit="celsius",precipitation_unit="mm")
        if kind=="marine":p["cell_selection"]="sea"
    return p,interval

def parse_series(raw,kind,interval,variables,requested):
    if not isinstance(raw,dict) or raw.get("error"):raise ValueError("Provider indicates an error")
    if raw.get("utc_offset_seconds",0)!=0:raise ValueError("Expected UTC time axis")
    data=raw.get(interval) or {};ts=data.get("time")
    if not isinstance(ts,list) or not 1<=len(ts)<=9000:raise ValueError("Missing or oversized time series")
    instants=[utc(t) for t in ts]
    if len(set(instants))!=len(instants) or any(b<=a for a,b in zip(instants,instants[1:])):raise ValueError("Timestamp axis not increasing")
    units=raw.get(interval+"_units") or {}
    result={}
    for v in variables:
        a=data.get(v)
        if not isinstance(a,list) or len(a)!=len(ts):raise ValueError("Missing or invalid "+v)
        if v not in units or not isinstance(units[v],str):raise ValueError("Missing units for "+v)
        result[v]=[finite_or_null(x) for x in a]
    grid=coords(raw["latitude"],raw["longitude"])
    return dict(kind=kind,source=SOURCE[kind],requested=list(requested),grid=list(grid),times=[t.isoformat().replace("+00:00","Z") for t in instants],interval=interval,series=result,units={v:units[v] for v in variables},retrieved=now().isoformat(),model=raw.get("model","Provider selection" if kind!="archive" else "ERA5 requested"))
def get_series(kind,points,variables,days=3,past=0,start=None,end=None):
    p,interval=params(kind,points,variables,days,past,start,end)
    raw=json.loads(fetch_bytes(kind,p))
    items=raw if isinstance(raw,list) else [raw]
    if len(items)!=len(points):raise ValueError("Provider location count mismatch")
    return [parse_series(item,kind,interval,variables,point) for item,point in zip(items,points)]
def parse_gdacs(data):
    """GeoRSS event points only, not a forecast track, radius, or warning geometry."""
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():raise ValueError("Unexpected XML")
    root=ET.fromstring(data)
    if root.tag.split("}")[-1].lower()!="rss" or root.find("channel") is None:raise ValueError("Unexpected GDACS RSS")
    out=[]
    for item in root.findall("./channel/item"):
        fields={c.tag.split("}")[-1].lower():(c.text or "").strip() for c in item}
        ev=fields.get("eventtype","").upper()
        if ev not in ("TC","FL"):continue
        try:
            y,x=coords(*map(float,fields["point"].split()))
        except (KeyError,ValueError,TypeError):continue
        out.append(dict(event_type=ev,title=fields.get("title","GDACS event")[:200],id=fields.get("eventid","")[:100],country=fields.get("country","")[:200],alert=fields.get("alertlevel","")[:40],published=fields.get("pubdate","")[:100],lat=y,lon=x))
    return out
def get_gdacs():
    return dict(events=parse_gdacs(fetch_bytes("gdacs")),source=SOURCE["gdacs"],retrieved=now().isoformat())

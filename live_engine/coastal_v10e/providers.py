"""Bounded public weather-model acquisition. Exact date/time, units and returned grid points retained."""
import math,json,hashlib
from pathlib import Path
from datetime import datetime,timezone,date,timedelta
from urllib.request import urlopen,Request
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/coastal_v10e"
ERA="https://archive-api.open-meteo.com/v1/archive"
WEATHER="https://api.open-meteo.com/v1/forecast"
MARINE="https://marine-api.open-meteo.com/v1/marine"
GLOBAL={"Mumbai":(19.08,72.88),"Mangaluru":(12.87,74.98),"Chennai":(13.08,80.27),"Kolkata":(22.57,88.36),"Delhi":(28.61,77.21),"Guwahati":(26.14,91.74),"Dhaka":(23.81,90.41),"Yangon":(16.87,96.20),"Hanoi":(21.03,105.85),"Guangzhou":(23.13,113.26),"Darwin":(-12.46,130.84),"Niamey":(13.51,2.11),"Tucson":(32.22,-110.97),"Manaus":(-3.12,-60.02),"Brasilia":(-15.79,-47.88),"Accra":(5.56,-0.20)}
INDIA=list(GLOBAL)[:6]
TRANSECT={f"{x:.2f}°E":(12.94,x) for x in (74.9,75.15,75.4,75.65,75.9,76.15,76.4,76.65)}
REGIONAL={f"{y}N {x}E":(y,x) for y in (8,12,16,20) for x in (70,74,78,82)}
CYCLONE={"Chennai":(13.08,80.27),"Puducherry":(11.93,79.81),"Cuddalore":(11.75,79.76),"Villupuram":(11.94,79.49)}
COAST={"Mangaluru":(12.87,74.98)}
SEA={"Offshore Mangaluru":(12.87,74.7)}
PRESSURES=(850,700,500)
VARIABLES={"precipitation":"mm","surface_pressure":"hPa","total_column_integrated_water_vapour":"kg/m²"}
for p in PRESSURES:
    for k,u in (("temperature","°C"),("relative_humidity","%"),("wind_speed","m/s"),("wind_direction","°")):VARIABLES[f"{k}_{p}hPa"]=u
MARINE_VARS={"sea_level_height_msl":"m","wave_height":"m"}
NAMES={"global_rainfall","ghats_transect","fengal_rainfall","regional_moisture","coastal_weather","coastal_marine"}
def now():return datetime.now(timezone.utc).isoformat()
def request(url):
    req=Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/COASTAL-V1.0E","Accept":"application/json"})
    with urlopen(req,timeout=35) as f:raw=f.read(8_000_001)
    if len(raw)>8_000_000:raise ValueError("Provider response too large")
    return json.loads(raw)
def checked_points(points):
    if not isinstance(points,dict) or not 1<=len(points)<=20:raise ValueError("1–20 named point locations required")
    for k,(y,x) in points.items():
        if not isinstance(k,str) or not k or not math.isfinite(y) or not math.isfinite(x) or abs(y)>90 or abs(x)>180:raise ValueError("Invalid point")
    return dict(latitude=",".join(str(y) for y,x in points.values()),longitude=",".join(str(x) for y,x in points.values()))
def numeric(values,length,k):
    if not isinstance(values,list) or len(values)!=length:raise ValueError("Bad series length: "+k)
    for z in values:
        if z is None:continue
        if not isinstance(z,(int,float)) or isinstance(z,bool) or not math.isfinite(z):raise ValueError("Invalid numerical value")
        if k.startswith(("precipitation","wind_speed","total_column","wave_height")) and z<0:raise ValueError("Negative value: "+k)
        if k.startswith("relative_humidity") and not 0<=z<=100:raise ValueError("Humidity range")
        if k.startswith("wind_direction") and not 0<=z<=360:raise ValueError("Direction range")
        if k=="surface_pressure" and z<=0:raise ValueError("Pressure range")
    return values
def parse(raw,points,interval,variables,expected=None):
    items=raw if isinstance(raw,list) else [raw]
    if len(items)!=len(points):raise ValueError("Location count mismatch")
    rows=[]
    for (name,requested),g in zip(points.items(),items):
        if g.get("utc_offset_seconds")!=0:raise ValueError("Expected UTC")
        tt=g[interval]["time"];units=g[interval+"_units"]
        if not isinstance(tt,list) or not tt:raise ValueError("No time axis")
        if expected is not None:
            if tt!=expected:raise ValueError("Daily date axis mismatch")
        else:
            times=[datetime.fromisoformat(t) for t in tt]
            if any(t.minute or t.second or t.tzinfo for t in times) or any(b-a!=timedelta(hours=1) for a,b in zip(times,times[1:])):raise ValueError("Hourly UTC timestamps must be regular")
            if len(tt)>168:raise ValueError("Hourly result too long")
        vals={}
        for k,u in variables.items():
            if units.get(k)!=u:raise ValueError(f"Unexpected {k} units: {units.get(k)}")
            vals[k]=numeric(g[interval][k],len(tt),k)
        y,x=float(g["latitude"]),float(g["longitude"])
        if not -90<=y<=90 or not -180<=x<=180:raise ValueError("Returned grid coordinates invalid")
        el=g.get("elevation");el=el if isinstance(el,(float,int)) and math.isfinite(el) else None
        rows.append(dict(site=name,requested=list(requested),grid=[y,x],provider_elevation_m=el,time_utc=tt,values=vals))
    return rows
def rain(points,start,end):
    a,b=date.fromisoformat(str(start)),date.fromisoformat(str(end))
    if b<a or (b-a).days>365 or b>datetime.now(timezone.utc).date()-timedelta(days=7):raise ValueError("Historical range up to 366 days, ending ≥7 days ago")
    params=checked_points(points);params.update(daily="precipitation_sum",start_date=str(a),end_date=str(b),models="era5",timezone="GMT")
    url=ERA+"?"+urlencode(params)
    expected=[(a+timedelta(days=i)).isoformat() for i in range((b-a).days+1)]
    return {"kind":"ERA5 reanalysis grid-point daily precipitation, not station observations or basin averages","source":url,"retrieved_utc":now(),"interval":"daily","units":{"precipitation_sum":"mm"},"series":parse(request(url),points,"daily",{"precipitation_sum":"mm"},expected)}
def forecast(points,marine=False,days=3,moisture=True):
    if not 1<=days<=7:raise ValueError("1–7 forecast days")
    vv=MARINE_VARS if marine else VARIABLES if moisture else {"precipitation":"mm"}
    params=checked_points(points);params.update(hourly=",".join(vv),forecast_days=days,timezone="GMT",cell_selection="sea" if marine else "nearest")
    if not marine:params.update(models="gfs_seamless",wind_speed_unit="ms")
    url=(MARINE if marine else WEATHER)+"?"+urlencode(params)
    return {"kind":"Open-Meteo marine forecast model grid samples, sea level relative to mean sea level" if marine else "Open-Meteo GFS Seamless requested forecast model grid samples; not observed", "source":url,"retrieved_utc":now(),"interval":"hourly","units":vv,"series":parse(request(url),points,"hourly",vv)}
def jobs(archive=False):
    f={"regional_moisture":lambda:forecast(REGIONAL),"coastal_weather":lambda:forecast(COAST,moisture=False),"coastal_marine":lambda:forecast(SEA,marine=True)}
    if archive:return {"global_rainfall":lambda:rain(GLOBAL,"2025-01-01","2025-12-31"),"ghats_transect":lambda:rain(TRANSECT,"2025-01-01","2025-12-31"),"fengal_rainfall":lambda:rain(CYCLONE,"2024-11-23","2024-12-04"),**f}
    return f
def read_snapshot(name):
    if name not in NAMES:raise ValueError("Unknown dataset")
    for kind in ("latest","archive"):
        f=DATA/kind/(name+".json")
        if not f.is_file():continue
        raw=f.read_bytes();manifest=json.loads((f.parent/"manifest.json").read_text())
        if hashlib.sha256(raw).hexdigest()!=manifest.get(f.name):raise ValueError("Snapshot checksum mismatch")
        return json.loads(raw),kind
    raise ValueError("No successful snapshot for "+name)

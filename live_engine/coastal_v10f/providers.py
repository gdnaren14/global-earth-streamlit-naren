"""Provider adapters. No fabricated replacement values; exact source dates retained."""
import csv, hashlib, io, json, math, os, threading, tempfile
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/coastal_v10f"
_SNAPSHOT_LOCK=threading.RLock()
_REFRESH_LOCK=threading.Lock()
NINO="https://www.cpc.ncep.noaa.gov/data/indices/ersst5.nino.mth.91-20.ascii"
DMI="https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data"
RMM="https://www.bom.gov.au/climate/mjo/graphics/rmm.74toRealtime.txt"
OISST="https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr"
ERSST="https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/netcdf"
WEATHER="https://api.open-meteo.com/v1/forecast"
MARINE="https://marine-api.open-meteo.com/v1/marine"
ERA="https://archive-api.open-meteo.com/v1/archive"
POINTS=[(y,x) for y in (8,12,16,20) for x in (58,65,72,84,90)]
PAIR_POINTS={"Arabian Sea–Mangaluru":(12,72), "Bay of Bengal–Chennai":(12,84)}
RAIN_POINTS=[(12.87,74.98),(13.08,80.27)]
WIND_VARS={"temperature_2m":"°C","relative_humidity_2m":"%","surface_pressure":"hPa","wind_speed_10m":"m/s","wind_direction_10m":"°"}
MARINE_VARS={"sea_surface_temperature":"°C"}
def now(): return datetime.now(timezone.utc).isoformat()
def download(url,limit=16_000_000):
    with urlopen(Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/COASTAL-V1.0F"}),timeout=45) as f:
        b=f.read(limit+1)
    if len(b)>limit: raise ValueError("Provider response too large")
    return b
def wrap(source,kind,rows,raw=None,**meta):
    if not rows: raise ValueError("No valid provider records")
    return dict(source=source,kind=kind,retrieved_utc=now(),source_sha256=hashlib.sha256(raw).hexdigest() if raw is not None else None,rows=rows,**meta)
def parse_nino(raw):
    rows=[]
    for line in raw.decode().splitlines():
        a=line.split()
        if len(a)!=10 or not a[0].isdigit():continue
        y,m=int(a[0]),int(a[1]);v=float(a[-1])
        if abs(v)<15: rows.append(dict(time=date(y,m,1).isoformat(),nino34_C=v))
    return wrap(NINO,"NOAA CPC ERSSTv5 monthly Niño 3.4 anomaly, 1991–2020 baseline",rows,raw)
def parse_dmi(raw):
    rows=[]
    for line in raw.decode().splitlines():
        a=line.split()
        if len(a)!=13 or not a[0].isdigit():continue
        for m,v in enumerate(a[1:],1):
            v=float(v)
            if abs(v)<15:rows.append(dict(time=date(int(a[0]),m,1).isoformat(),dmi_C=v))
    return wrap(DMI,"NOAA PSL HadISST DMI monthly SST anomaly gradient",rows,raw)
def parse_rmm(raw):
    rows=[]
    for line in raw.decode().splitlines():
        a=line.split()
        if len(a)<7 or not a[0].isdigit():continue
        t=date(*map(int,a[:3])); x,y,p,amp=float(a[3]),float(a[4]),int(a[5]),float(a[6])
        if not all(math.isfinite(v) for v in (x,y,amp)) or max(abs(x),abs(y),amp)>30 or not 1<=p<=8 or amp<0:continue
        if abs(math.hypot(x,y)-amp)>0.025:raise ValueError("Inconsistent RMM amplitude")
        rows.append(dict(time=t.isoformat(),rmm1=x,rmm2=y,phase=p,amplitude=amp))
    return wrap(RMM,"Australian Bureau of Meteorology RMM daily index; method changed in 2014",rows,raw)
def check_times(rows):
    t=[r["time"] for r in rows]
    if t!=sorted(set(t)):raise ValueError("Duplicate or unordered timestamps")
def oisst_url(day):
    d=date.fromisoformat(str(day));s=d.strftime("%Y%m%d")
    return f"{OISST}/{s[:6]}/oisst-avhrr-v02r01.{s}.nc"
def ersst_url(y,m): return f"{ERSST}/ersst.v5.{y}{m:02}.nc"
def read_sst(raw,expected,monthly=False):
    from netCDF4 import Dataset,num2date
    with Dataset("memory.nc",memory=raw) as ds:
        av=ds.variables
        tv=av["time"];dates=num2date(tv[:],tv.units,getattr(tv,"calendar","standard"))
        if len(dates)!=1 or dates[0].strftime("%Y-%m" if monthly else "%Y-%m-%d")!=str(expected)[:7 if monthly else 10]:raise ValueError("SST time mismatch")
        lat=np.asarray(av["lat"][:],float);lon=np.asarray(av["lon"][:],float)
        lon=(lon+180)%360-180
        temp=av["sst"]
        if temp.units.lower() not in ("degc","degree_c","degrees_c","degree_celsius","degrees_celsius","celsius","degree celsius","degrees c","degree_celsius","°c"):raise ValueError("Unexpected SST unit "+str(temp.units))
        v=np.ma.asarray(temp[:]).squeeze()
        if v.shape!=(lat.size,lon.size):raise ValueError("SST shape mismatch")
        v=np.ma.filled(v.astype(float),np.nan)
        if np.any(np.isfinite(v)&((v< -3)|(v>45))):raise ValueError("SST out of range")
        return lat,lon,v
def parse_oisst(raw,day):
    lat,lon,v=read_sst(raw,day); rows=[]
    # 1-degree center sampling from the native 1/4-degree analysis grid.
    ys=np.where((lat>=4)&(lat<=26))[0][::4]
    xs=np.where((lon>=48)&(lon<=102))[0][::4]
    for i in ys:
        for j in xs:
            if np.isfinite(v[i,j]):rows.append(dict(time=str(day),lat=float(lat[i]),lon=float(lon[j]),sst_C=round(float(v[i,j]),3)))
    return wrap(oisst_url(day),"NOAA NCEI OISST v2.1 daily analyzed SST; 1° sampled grid, not in-situ point observations",rows,raw)
def parse_ersst(raw,y,m):
    dt=f"{y}-{m:02}-01";lat,lon,v=read_sst(raw,dt,True);rows=[]
    for name,(a,b) in PAIR_POINTS.items():
        i=int(np.argmin(abs(lat-a)));j=int(np.argmin(abs(lon-b)))
        if np.isfinite(v[i,j]):rows.append(dict(time=dt,site=name,lat=float(lat[i]),lon=float(lon[j]),sst_C=round(float(v[i,j]),4)))
    return rows
def forecast_url(marine=False):
    vv=MARINE_VARS if marine else WIND_VARS
    p=dict(latitude=",".join(str(y) for y,x in POINTS),longitude=",".join(str(x) for y,x in POINTS),forecast_days=3,timezone="GMT",hourly=",".join(vv),cell_selection="sea" if marine else "nearest")
    if not marine:p.update(models="gfs_seamless",wind_speed_unit="ms")
    return (MARINE if marine else WEATHER)+"?"+urlencode(p)
def rain_url(y):
    return ERA+"?"+urlencode(dict(latitude="12.87,13.08",longitude="74.98,80.27",start_date=f"{y}-01-01",end_date=f"{y}-12-31",daily="precipitation_sum",models="era5",timezone="GMT"))
def parse_points(raw,marine=False,year=None):
    points=RAIN_POINTS if year else POINTS
    variables={"precipitation_sum":"mm"} if year else MARINE_VARS if marine else WIND_VARS
    interval="daily" if year else "hourly";data=json.loads(raw)
    if not isinstance(data,list) or len(data)!=len(points):raise ValueError("Point count")
    rows=[]
    for i,((a,b),g) in enumerate(zip(points,data)):
        if g["utc_offset_seconds"]!=0:raise ValueError("Expected UTC")
        gridlat,gridlon=float(g["latitude"]),float(g["longitude"])
        if not -90<=gridlat<=90 or not -180<=gridlon<=180:raise ValueError("Bad provider coordinates")
        time=g[interval]["time"]
        parsed=pd.to_datetime(time,utc=True)
        if len(time)==0 or len(time)>366 or not parsed.is_unique or not parsed.is_monotonic_increasing:raise ValueError("Bad time axis")
        delta=pd.Timedelta(days=1) if year else pd.Timedelta(hours=1)
        if len(time)>1 and not ((parsed[1:]-parsed[:-1])==delta).all():raise ValueError("Time gap")
        if year and (time[0]!=f"{year}-01-01" or time[-1]!=f"{year}-12-31"):raise ValueError("Incomplete year")
        for k,u in variables.items():
            if g[interval+"_units"].get(k)!=u or len(g[interval][k])!=len(time):raise ValueError("Units or length mismatch: "+k)
        for j,t in enumerate(time):
            result=dict(time=t,site=list(PAIR_POINTS)[i] if year else f"P{i+1:02}",requested_lat=a,requested_lon=b,lat=gridlat,lon=gridlon)
            for k in variables:
                v=g[interval][k][j]
                if v is not None:
                    v=float(v)
                    limits={"sea_surface_temperature":(-3,45),"temperature_2m":(-90,65),"relative_humidity_2m":(0,100),"surface_pressure":(100,1100),"wind_speed_10m":(0,150),"wind_direction_10m":(0,360),"precipitation_sum":(0,2000)}
                    lo,hi=limits[k]
                    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError("Physical range: "+k)
                result[k]=v
            rows.append(result)
    url=rain_url(year) if year else forecast_url(marine)
    desc="ERA5 daily grid-point precipitation reanalysis" if year else "Marine SST model forecast, sea-selected grid" if marine else "GFS Seamless requested forecast model; 10-m wind from direction"
    return wrap(url,desc,rows,raw,units=variables)
def atomic(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix=path.name+".",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(b)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)
def save(name,payload,folder):
    with _SNAPSHOT_LOCK:return _save(name,payload,folder)
def _save(name,payload,folder):
    if not payload.get("rows"):raise ValueError("Empty dataset")
    p=folder/(name+".json")
    b=json.dumps(payload,allow_nan=False,separators=(",",":")).encode()
    mf=folder/"manifest.json"
    manifest=json.loads(mf.read_text()) if mf.exists() else {}
    atomic(p,b);manifest[p.name]=hashlib.sha256(b).hexdigest();atomic(mf,json.dumps(manifest,indent=2).encode())
NAMES=("nino","dmi","rmm","oisst","weather","marine","ersst_history","rain_history","fengal_sst")
def load(name):
    with _SNAPSHOT_LOCK:return _load(name)
def _load(name):
    if name not in NAMES:raise ValueError("Unknown dataset")
    for folder in (DATA/"latest",DATA/"archive"):
        p=folder/(name+".json")
        if p.exists():
            b=p.read_bytes();m=json.loads((folder/"manifest.json").read_text())
            if m.get(p.name)!=hashlib.sha256(b).hexdigest():raise ValueError("Checksum mismatch "+name)
            return json.loads(b),folder.name
    raise FileNotFoundError(name+" unavailable")
def jobs():
    day=(datetime.now(timezone.utc).date()-timedelta(days=45)).isoformat()
    return {"nino":lambda:parse_nino(download(NINO)),"dmi":lambda:parse_dmi(download(DMI)),"rmm":lambda:parse_rmm(download(RMM)),
            "oisst":lambda:parse_oisst(download(oisst_url(day)),day),"weather":lambda:parse_points(download(forecast_url())),
            "marine":lambda:parse_points(download(forecast_url(True)),True)}
def refresh(names=None):
    if not _REFRESH_LOCK.acquire(blocking=False):return {"refresh":{"state":"busy; another local refresh is in progress"}}
    try:return _refresh(names)
    finally:_REFRESH_LOCK.release()
def _refresh(names=None):
    status={}
    job=jobs()
    for name in (names if names is not None else job):
        try:
            p=job[name]()
            if name in ("nino","dmi","rmm"):check_times(p["rows"])
            # Reject a provider rollback rather than replacing a newer valid snapshot.
            try: old,_=load(name)
            except FileNotFoundError:old=None
            if old is not None and max(r["time"] for r in p["rows"])<max(r["time"] for r in old["rows"]):raise ValueError("Older provider time than cached snapshot")
            save(name,p,DATA/"latest");status[name]={"state":"success","rows":len(p["rows"]),"last_time":max(r["time"] for r in p["rows"])}
        except Exception as e:status[name]={"state":"failed; previous snapshot retained","error":str(e)}
    atomic(DATA/"latest"/"refresh_status.json",json.dumps({"utc":now(),"providers":status},indent=2).encode())
    return status

"""Public sources, bounded acquisitions, normalized numeric snapshots and checksums."""
import hashlib, json, math, os, tempfile, threading
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from datetime import date,datetime,timedelta,timezone
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/coastal_v10g"
MARINE="https://marine-api.open-meteo.com/v1/marine"
SLA="https://coastwatch.noaa.gov/data/pub0015/coastwatch/rads/sla/rads_global_nrt_sla_latest.nc"
MHW="https://www.star.nesdis.noaa.gov/pub/socd/mecb/crw/data/marine_heatwave/v1.0.1/category/nc"
SMAP="https://www.star.nesdis.noaa.gov/data/socd1/coastwatch/products/smap/nc"
WOA="https://www.ncei.noaa.gov/thredds-ocean/ncss/grid/woa23/DATA/salinity/netcdf/decav91C0/1.00/woa23_decav91C0_s12_01.nc"
OISST="https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr"
# Explicit broad sampling; not global gridded model data. Points checked against the returned sea grid.
GLOBAL=[(y,x) for y,xs in [(-50,[-150,-100,-50,0,50,100,150]),(-30,[-150,-110,-35,-10,50,80,105,165]),(-10,[-155,-120,-90,-25,5,50,75,95,165]),(10,[-160,-130,-100,-40,-20,58,72,88,140,165]),(30,[-160,-130,-75,-50,-25,150,170]),(50,[-165,-145,-35,-20,170])] for x in xs]
# Regional lattice of wet locations (plus candidate locations filtered by proximity to provider grid)
REGIONAL=[(y,x) for y in (5,9,13,17,21) for x in (55,61,67,72,85,89,93)]
SOMALI=[(y,x) for y in (-2,1,4,7,10) for x in (48,52,56)]
EQUATOR=[(y,x) for y in (-3,0,3) for x in (55,65,75,85,95)]
COAST=[("Mangaluru offshore",12.87,74.7),("Mumbai offshore",19.0,72.65),("Kochi offshore",9.98,76.08),("Chennai offshore",13.08,80.5),("Visakhapatnam offshore",17.65,83.45),("Paradip offshore",20.15,86.85),("Kandla Gulf approach",22.2,69.6)]
VARS={"ocean_current_velocity":"m/s","ocean_current_direction":"°","sea_surface_temperature":"°C","sea_level_height_msl":"m","wave_height":"m","invert_barometer_height":"m"}
BOUNDS={"ocean_current_velocity":(0,20),"ocean_current_direction":(0,360),"sea_surface_temperature":(-3,45),"sea_level_height_msl":(-20,20),"wave_height":(0,40),"invert_barometer_height":(-10,10)}
NAMES=("currents","coastal","sla","mhw","salinity","upwelling")
_LOCK=threading.RLock();_REFRESH=threading.Lock()
def now():return datetime.now(timezone.utc).isoformat()
def download(url,limit=40_000_000):
    with urlopen(Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/COASTAL-V1.0G"}),timeout=55) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError("Response exceeds size limit or is empty")
    return b
def sha(b):return hashlib.sha256(b).hexdigest()
def wrap(source,kind,rows,raw=None,**meta):
    if not rows:raise ValueError("No valid records")
    return dict(source=source,kind=kind,retrieved_utc=now(),source_sha256=sha(raw) if raw is not None else None,rows=rows,**meta)
def marine_url(points,days=3):
    p=dict(latitude=",".join(str(x[1]) for x in points),longitude=",".join(str(x[2]) for x in points),hourly=",".join(VARS),forecast_days=days,timezone="GMT",cell_selection="sea",wind_speed_unit="ms")
    return MARINE+"?"+urlencode(p)
def dist(y,x,a,b):
    p,q=np.deg2rad(y),np.deg2rad(a);z=np.sin((q-p)/2)**2+np.cos(p)*np.cos(q)*np.sin(np.deg2rad(b-x)/2)**2
    return 6371*2*np.arcsin(np.sqrt(np.clip(z,0,1)))
def current_points():
    # unique ordered candidate sites including regional overlap, with stable IDs.
    return [(f"P{i+1:03d}",y,x) for i,(y,x) in enumerate(dict.fromkeys(GLOBAL+REGIONAL+SOMALI+EQUATOR))]
def batches():
    pts=current_points();return [pts[i:i+18] for i in range(0,len(pts),18)]
def parse_marine(raw,points,days):
    obj=json.loads(raw)
    if not isinstance(obj,list):obj=[obj]
    if len(obj)!=len(points):raise ValueError("Provider point count mismatch")
    rows=[];excluded=[];axis=None
    for (name,y,x),d in zip(points,obj):
        if d.get("utc_offset_seconds")!=0:raise ValueError("Expected UTC")
        rlat,rlon=float(d["latitude"]),float(d["longitude"])
        if not -90<=rlat<=90 or not -180<=rlon<=180:raise ValueError("Bad returned location")
        offset=float(dist(y,x,rlat,rlon));h=d["hourly"];unit=d["hourly_units"];times=h["time"];t=pd.to_datetime(times,utc=True)
        if len(t)!=days*24 or not t.is_unique or not t.is_monotonic_increasing or not ((t[1:]-t[:-1])==pd.Timedelta(hours=1)).all():raise ValueError("Unexpected forecast hour axis")
        if axis is None:axis=times
        if times!=axis:raise ValueError("Mismatched location time axes")
        for k,u in VARS.items():
            if unit.get(k)!=u or len(h[k])!=len(times):raise ValueError("Unexpected unit/length: "+k+":"+str(unit.get(k)))
        if offset>75:excluded.append(dict(site=name,requested_lat=y,requested_lon=x,offset_km=offset));continue
        for i,time in enumerate(times):
            row=dict(time=time,site=name,requested_lat=y,requested_lon=x,lat=rlat,lon=rlon,offset_km=round(offset,3))
            for k in VARS:
                v=h[k][i]
                if v is not None:
                    v=float(v);a,b=BOUNDS[k]
                    if not math.isfinite(v) or not a<=v<=b:raise ValueError("Out of range "+k)
                row[k]=v
            rows.append(row)
    return rows,excluded
def fetch_currents():
    rows=[];excluded=[];files=[]
    for pts in batches():
        url=marine_url(pts);raw=download(url);r,e=parse_marine(raw,pts,3);rows.extend(r);excluded.extend(e);files.append(dict(url=url,sha256=sha(raw)))
    if len({r["time"] for r in rows})!=72:raise ValueError("Current batches did not share a 72-hour axis")
    if len({r["site"] for r in rows})<30:raise ValueError("Insufficient locations")
    return wrap(MARINE,"Open-Meteo marine current model forecast (includes Eulerian, wave and tidal components), heading TO; sparse point samples",rows,files=files,excluded=excluded)
def fetch_coastal():
    url=marine_url(COAST,5);raw=download(url);rows,excluded=parse_marine(raw,COAST,5)
    return wrap(url,"Open-Meteo marine model forecast sea-level height referenced to global mean sea level (MSL); offshore sample, not tide gauge or hazard prediction",rows,raw,excluded=excluded)
def mhw_url(d):
    return f"{MHW}/{d.year}/noaa-crw_mhw_v1.0.1_category_{d:%Y%m%d}.nc"
def sal_url(d):
    return f"{SMAP}/SP_D{d:%Y%j}_Map_SATSSS_data_8days.nc"
def woa_url():
    return WOA+"?"+urlencode(dict(var="s_an",north=60,south=-60,west=-180,east=180,horizStride=2,vertCoord=0,accept="netcdf4"))
def sst_url(day):
    d=date.fromisoformat(str(day));return f"{OISST}/{d:%Y%m}/oisst-avhrr-v02r01.{d:%Y%m%d}.nc"
def decoded_time(ds):
    from netCDF4 import num2date
    v=ds.variables["time"]
    a=num2date(v[:],v.units,getattr(v,"calendar","standard"))
    if len(a)!=1:raise ValueError("Expected one time in the gridded file")
    return a[0].strftime("%Y-%m-%dT%H:%M:%SZ")
def axis_grid(ds,latkey,lonkey):
    lat=np.asarray(ds[latkey][:],float);lon=np.asarray(ds[lonkey][:],float)
    lon=(lon+180)%360-180;yi=np.argsort(lat);xi=np.argsort(lon)
    lat=lat[yi];lon=lon[xi]
    if not (np.isfinite(lat).all() and np.isfinite(lon).all() and np.all(np.diff(lat)>0) and np.all(np.diff(lon)>0)):raise ValueError("Invalid coordinates")
    return lat,lon,yi,xi
def field(ds,k,yi,xi,units=None):
    v=ds[k]
    if units is not None and str(getattr(v,"units","")) not in units:raise ValueError("Unexpected units "+k)
    a=np.ma.filled(np.ma.asarray(v[:]).squeeze().astype(float),np.nan)
    if a.ndim!=2 or a.shape!=(len(yi),len(xi)):raise ValueError("Unexpected field dimensions "+k)
    return a[np.ix_(yi,xi)]
def grid_rows(lat,lon,fields,time,step_global,step_region,required,limits):
    """Record actual native-grid centers on two independent thinned grids; no infilling."""
    rows=[]
    for grid,ys,xs in (
        ("global",np.where((lat>=-78)&(lat<=78))[0][::step_global],np.arange(len(lon))[::step_global]),
        ("regional",np.where((lat>=-20)&(lat<=30))[0][::step_region],np.where((lon>=40)&(lon<=105))[0][::step_region])):
        for i in ys:
            for j in xs:
                v=fields[required][i,j];lo,hi=limits[required]
                if not np.isfinite(v) or not lo<=v<=hi:continue
                row=dict(time=time,grid=grid,lat=round(float(lat[i]),6),lon=round(float(lon[j]),6))
                for name,z in fields.items():
                    vv=z[i,j];a,b=limits[name]
                    row[name]=round(float(vv),6) if np.isfinite(vv) and a<=vv<=b else None
                rows.append(row)
    return rows
def parse_sla(raw,url=SLA):
    from netCDF4 import Dataset
    from .analysis import eddy_candidates
    with Dataset("memory.nc",memory=raw) as ds:
        t=decoded_time(ds)
        if not 2017<=int(t[:4]) or date.fromisoformat(t[:10])>datetime.now(timezone.utc).date():raise ValueError("SLA date")
        lat,lon,yi,xi=axis_grid(ds,"latitude","longitude")
        z=field(ds,"sla",yi,xi,("m",));u=field(ds,"ugos",yi,xi,("m/s",));v=field(ds,"vgos",yi,xi,("m/s",))
        rows=grid_rows(lat,lon,dict(sla_m=z,u_m_s=u,v_m_s=v),t,16,2,"sla_m",dict(sla_m=(-4,4),u_m_s=(-10,10),v_m_s=(-10,10)))
        y=np.where((lat>=-20)&(lat<=30))[0];x=np.where((lon>=40)&(lon<=105))[0]
        ed=eddy_candidates(lat[y],lon[x],z[np.ix_(y,x)],radius=4,min_relief=.008)
        for r in ed:r["time"]=t
        return wrap(url,"NOAA RADS gridded daily mapped altimetry SLA and absolute geostrophic currents (provider ugos/vgos); experimental, not total surface drift",rows,raw,eddy_candidates=ed,native_deg=.25,global_sample_deg=4,regional_sample_deg=.5,created=str(getattr(ds,"date_created","")),eddy_window_native_cells=9)
def parse_mhw(raw,d):
    from netCDF4 import Dataset
    with Dataset("memory.nc",memory=raw) as ds:
        t=decoded_time(ds)
        if t[:10]!=str(d):raise ValueError("MHW file date mismatch")
        # Native file is ~26M cells. Read strided subsets rather than constructing a Python object per pixel.
        lats=np.asarray(ds["lat"][:],float);lons=np.asarray(ds["lon"][:],float);rows=[]
        for gid,yix,xix in [("global",np.where((lats>=-78)&(lats<=78))[0][::80],np.arange(len(lons))[::80]),("regional",np.where((lats>=-20)&(lats<=30))[0][::20],np.where((lons>=40)&(lons<=105))[0][::20])]:
            # Dimension indexing is orthogonal in netCDF4. Select actual centers and valid-water mask.
            v=np.ma.filled(np.ma.asarray(ds["heatwave_category"][0,yix,xix]).astype(float),np.nan)
            mask=np.ma.filled(np.ma.asarray(ds["mask"][0,yix,xix]).astype(float),np.nan)
            for i,j in zip(*np.where(np.isfinite(v)&(v>=0)&(v<=5)&(mask==0))):
                rows.append(dict(time=t,grid=gid,lat=round(float(lats[yix[i]]),6),lon=round(float((lons[xix[j]]+180)%360-180),6),category=int(v[i,j])))
        if not rows:raise ValueError("No valid MHW wet cells")
        return rows
def fetch_mhw(end=None):
    end=end or datetime.now(timezone.utc).date()-timedelta(days=3)
    dates=[end-timedelta(days=i) for i in range(6,-1,-1)]
    rows=[];files=[];failures=[]
    def read(d):
        url=mhw_url(d)
        try:return d,url,download(url),None
        except Exception as e:return d,url,None,str(e)
    with ThreadPoolExecutor(max_workers=3) as ex:
        result=list(ex.map(read,dates))
    for d,url,raw,error in result:
        if raw is None:failures.append(dict(date=str(d),error=error));continue
        try:rows.extend(parse_mhw(raw,d));files.append(dict(url=url,sha256=sha(raw),date=str(d)))
        except Exception as e:failures.append(dict(date=str(d),error=str(e)))
    return wrap(MHW,"NOAA Coral Reef Watch v1.0.1 daily satellite marine heatwave category (per-day), sampled valid water centers",rows,files=files,failures=failures,global_sample_deg=4,regional_sample_deg=1,requested_days=7)

def parse_smap(raw,d):
    from netCDF4 import Dataset,num2date
    with Dataset("memory.nc",memory=raw) as ds:
        t=decoded_time(ds)
        try:
            center=datetime.fromisoformat(t.replace("Z","+00:00"))
            if not (abs((center.date()-d).days)<=10 and center.year>=2015):raise ValueError("date mismatch")
        except Exception as e:raise ValueError("SMAP file time is inconsistent with requested day; rejected") from e
        if "time_bnds" not in ds.variables:raise ValueError("No composite bounds")
        tv=ds["time"];q=num2date(ds["time_bnds"][:],tv.units,getattr(tv,"calendar","standard"))[0]
        lo,hi=q[0],q[1];c=num2date(tv[:],tv.units,getattr(tv,"calendar","standard"))[0]
        if not lo<=c<=hi or not 5<=(hi-lo).total_seconds()/86400<=10:raise ValueError("Invalid SMAP eight-day bounds")
        lat,lon,yi,xi=axis_grid(ds,"lat","lon");z=field(ds,"sss",yi,xi,("1e-3","1","PSU"))
        rows=grid_rows(lat,lon,dict(salinity=z),t,16,4,"salinity",dict(salinity=(.01,45)))
        return wrap(sal_url(d),"NOAA CoastWatch SMAP eight-day composite sea-surface salinity (provider numerical practical salinity scale); not in-situ measurement",rows,raw,composite_start=lo.strftime("%Y-%m-%dT%H:%M:%SZ"),composite_end=hi.strftime("%Y-%m-%dT%H:%M:%SZ"))
def parse_woa(raw):
    from netCDF4 import Dataset
    with Dataset("memory.nc",memory=raw) as ds:
        title=str(getattr(ds,"title",""))
        depth=float(ds["depth"][0])
        if "December 1991-2020" not in title or not 0<=depth<=2.5:raise ValueError("Unexpected WOA normal/reference depth")
        lat,lon,yi,xi=axis_grid(ds,"lat","lon");z=field(ds,"s_an",yi,xi,("1",))
        rows=grid_rows(lat,lon,dict(salinity=z),"climatology_1991-2020-12",1,1,"salinity",dict(salinity=(.01,45)))
        return wrap(woa_url(),"NOAA World Ocean Atlas 2023 objectively analyzed December near-surface practical salinity climate normal 1991–2020; NOT live",rows,raw,reference_period="1991–2020 December",returned_depth_m=depth,native_deg=1,sampled_deg=2)
def fetch_salinity():
    d=datetime.now(timezone.utc).date()-timedelta(days=14);return parse_smap(download(sal_url(d)),d)
PAIRS={
 "Somalia 7°N":((7.125,50.125),(7.125,53.875)),
 "Somalia 4°N":((4.125,48.375),(4.125,52.875)),
 "Oman 19°N":((19.125,58.875),(19.125,62.125)),
 "Mangaluru offshore transect":((12.875,74.125),(12.875,71.125)),
 "Kerala offshore transect":((10.125,75.375),(10.125,72.125))}
UPWELL_DATES=("2025-07-15","2025-12-15")
def parse_sst_pairs(raw,d):
    from netCDF4 import Dataset
    with Dataset("memory.nc",memory=raw) as ds:
        t=decoded_time(ds)
        if t[:10]!=str(d):raise ValueError("OISST day mismatch")
        lat,lon,yi,xi=axis_grid(ds,"lat","lon");z=field(ds,"sst",yi,xi,("Celsius","degree_C","°C"))
        rows=[]
        for site,pair in PAIRS.items():
            for role,(a,b) in zip(("coast","offshore"),pair):
                i=int(np.argmin(abs(lat-a)));j=int(np.argmin(abs(lon-b)))
                if np.isfinite(z[i,j]) and -3<=z[i,j]<=45 and dist(a,b,lat[i],lon[j])<=25:
                    rows.append(dict(time=str(d),site=site,role=role,lat=float(lat[i]),lon=float(lon[j]),sst_C=round(float(z[i,j]),3)))
        return rows
def fetch_upwelling():
    rows=[];files=[]
    for d in UPWELL_DATES:
        u=sst_url(d);b=download(u);rows.extend(parse_sst_pairs(b,d));files.append(dict(url=u,sha256=sha(b)))
    return wrap(OISST,"NOAA daily OISST native-grid paired coastal/offshore sample comparison; thermal contrast proxy, not vertical motion",rows,files=files)
def atomic(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix=path.name+".",suffix=".tmp")
    try:
        with os.fdopen(fd,"wb") as f:f.write(b)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)
def save(name,payload,folder):
    with _LOCK:
        if name not in NAMES+("salinity_climatology",) or not payload.get("rows"):raise ValueError("Invalid snapshot")
        b=json.dumps(payload,allow_nan=False,separators=(",",":")).encode();f=folder/(name+".json");mf=folder/"manifest.json"
        m=json.loads(mf.read_text()) if mf.exists() else {}
        atomic(f,b);m[f.name]=sha(b);atomic(mf,json.dumps(m,indent=2).encode())
def load(name):
    if name not in NAMES+("salinity_climatology",):raise ValueError("Unknown dataset")
    with _LOCK:
        for folder in (DATA/"latest",DATA/"archive"):
            f=folder/(name+".json")
            if f.exists():
                b=f.read_bytes();m=json.loads((folder/"manifest.json").read_text())
                if m.get(f.name)!=sha(b):raise ValueError("Snapshot checksum mismatch: "+name)
                return json.loads(b),folder.name
        raise FileNotFoundError(name+" unavailable")
def jobs():
    return {"currents":fetch_currents,"coastal":fetch_coastal,"sla":lambda:parse_sla(download(SLA)),"mhw":fetch_mhw,"salinity":fetch_salinity}
def retain_mhw_days(new,old):
    """Fill only identical prior valid dates in the new requested seven-day window."""
    new=dict(new);rows=list(new["rows"]);files=list(new.get("files",[]));retained=[]
    present={r["time"][:10] for r in rows}
    prior={f.get("date"):f for f in old.get("files",[])}
    for failure in new.get("failures",[]):
        day=failure.get("date")
        if day in present or day not in prior:continue
        subset=[r for r in old["rows"] if r["time"][:10]==day]
        if subset:
            rows.extend(subset);files.append({**prior[day],"retained_from_previous":True});retained.append(day)
    new["rows"]=sorted(rows,key=lambda r:(r["time"],r["grid"],r["lat"],r["lon"]))
    new["files"]=sorted(files,key=lambda f:f["date"]);new["retained_dates"]=retained
    return new
def refresh(names=None):
    if not _REFRESH.acquire(blocking=False):return {"refresh":{"state":"busy"}}
    try:
        status={};job=jobs()
        for name in names or job:
            try:
                x=job[name]();t=max(r["time"] for r in x["rows"])
                try:old,_=load(name)
                except FileNotFoundError:old=None
                if old is not None and t<max(r["time"] for r in old["rows"]):raise ValueError("Rollback rejected")
                if name=="mhw" and old is not None:x=retain_mhw_days(x,old)
                save(name,x,DATA/"latest");status[name]={"state":"success","valid_through":max(r["time"] for r in x["rows"]),"rows":len(x["rows"])}
                if name=="mhw":status[name].update(failed_downloads=x.get("failures",[]),retained_dates=x.get("retained_dates",[]))
            except Exception as e:status[name]={"state":"failed; prior data retained if present","error":str(e)}
        atomic(DATA/"latest/refresh_status.json",json.dumps(dict(utc=now(),providers=status),indent=2).encode())
        return status
    finally:_REFRESH.release()

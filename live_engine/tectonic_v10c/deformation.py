"""Validating point data, GNSS OLS velocities, local strain, and DEM grids."""
import csv,io,math
from collections import defaultdict
from datetime import datetime
import numpy as np
from live_engine.tectonic_v10b.gis import xy,finite
from live_engine.tectonic_v10b.providers import parse_time
MAX_BYTES=15_000_000
def records(raw,required,maxrows=60000):
    if len(raw)>MAX_BYTES:raise ValueError("File exceeds 15 MB")
    r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not set(required).issubset(r.fieldnames or []):raise ValueError("Missing columns: "+", ".join(sorted(set(required)-set(r.fieldnames or []))))
    out=[]
    for i,row in enumerate(r):
        if i>=maxrows:raise ValueError("Row cap exceeded; split dataset")
        out.append(row)
    if not out:raise ValueError("Empty observation table")
    return out
def number(v):
    if not finite(v):raise ValueError("Expected finite numeric measurement")
    return float(v)
def point(row):
    lon,lat=xy([row["longitude"],row["latitude"]]);return lat,lon
def insar(raw):
    cols=["longitude","latitude","los_mm","start_utc","end_utc"]
    out=[];seen=set()
    for r in records(raw,cols):
        lat,lon=point(r);start=parse_time(r["start_utc"]);end=parse_time(r["end_utc"])
        if start>=end:raise ValueError("Invalid acquisition interval")
        key=(lat,lon,start,end)
        if key in seen:raise ValueError("Duplicate LOS sample for interval")
        seen.add(key);c=None if not r.get("coherence") else number(r["coherence"])
        if c is not None and not 0<=c<=1:raise ValueError("Coherence outside [0,1]")
        out.append(dict(lat=lat,lon=lon,los_mm=number(r["los_mm"]),start_utc=start,end_utc=end,coherence=c))
    return out
def gnss(raw):
    required=["station","time_utc","latitude","longitude","east_mm","north_mm","up_mm"]
    out=[];seen=set();ref={}
    for r in records(raw,required):
        name=r["station"].strip();lat,lon=point(r);t=parse_time(r["time_utc"])
        if not name or len(name)>80:raise ValueError("Invalid station ID")
        if (name,t) in seen:raise ValueError("Duplicate station epoch")
        seen.add((name,t))
        if name in ref and max(abs(lat-ref[name][0]),abs(lon-ref[name][1]))>1e-5:raise ValueError("Station reference coordinates vary; normalize station reference first")
        ref[name]=(lat,lon)
        out.append(dict(station=name,time_utc=t,lat=lat,lon=lon,east_mm=number(r["east_mm"]),north_mm=number(r["north_mm"]),up_mm=number(r["up_mm"])))
    return sorted(out,key=lambda r:(r["station"],r["time_utc"]))
def velocities(rows,min_days=90):
    groups=defaultdict(list)
    for r in rows:groups[r["station"]].append(r)
    out=[];skipped=[]
    for name,rr in sorted(groups.items()):
        rr=sorted(rr,key=lambda r:r["time_utc"]);dates=[datetime.fromisoformat(r["time_utc"]) for r in rr]
        t=np.array([(d-dates[0]).total_seconds()/86400 for d in dates]);span=float(t[-1])
        if len(rr)<3 or span<min_days:skipped.append(name);continue
        t=t/365.2425;t=t-t.mean();sxx=float(t@t)
        if sxx<=0:skipped.append(name);continue
        result=dict(station=name,lat=rr[0]["lat"],lon=rr[0]["lon"],epochs=len(rr),span_days=span,first=rr[0]["time_utc"],last=rr[-1]["time_utc"])
        for v in ("east","north","up"):
            y=np.array([r[v+"_mm"] for r in rr]);slope=float(t@(y-y.mean())/sxx)
            err=y-y.mean()-slope*t;stderr=float(np.sqrt((err@err)/(len(rr)-2)/sxx))
            result[v+"_mm_yr"]=slope;result[v+"_formal_se_mm_yr"]=stderr
        out.append(result)
    return out,skipped
def strain(vel):
    if len(vel)<4:raise ValueError("At least four distinct non-collinear stations required")
    if len({r["station"] for r in vel})!=len(vel):raise ValueError("Duplicate station velocity")
    lat=np.array([r["lat"] for r in vel]);lon=np.array([r["lon"] for r in vel])
    if np.max(np.abs(lat))>60 or np.ptp(lon)>10:raise ValueError("Use a compact local network")
    center_lat=float(lat.mean());center_lon=float(lon.mean())
    x=(lon-center_lon)*111.195*np.cos(np.deg2rad(center_lat));y=(lat-center_lat)*111.195
    if max(np.ptp(x),np.ptp(y))>700:raise ValueError("Network extent exceeds 700 km")
    scale=max(float(np.ptp(x)),float(np.ptp(y)))
    if scale<=0:raise ValueError("Coincident station coordinates")
    A=np.column_stack([np.ones(len(x)),x/scale,y/scale])
    if np.linalg.matrix_rank(A)<3 or np.linalg.cond(A)>100:raise ValueError("Non-collinear well-conditioned network required")
    v=np.array([[r["east_mm_yr"],r["north_mm_yr"]] for r in vel])
    beta=np.linalg.lstsq(A,v,rcond=None)[0]
    grad=beta[1:,:].T/scale # mm/yr per km == microstrain/yr numerically
    eps=(grad+grad.T)/2;rot=(grad[1,0]-grad[0,1])/2
    principal=np.linalg.eigvalsh(eps);res=v-A@beta
    return dict(stations=len(vel),center_lat=center_lat,center_lon=center_lon,exx_microstrain_yr=float(eps[0,0]),eyy_microstrain_yr=float(eps[1,1]),exy_microstrain_yr=float(eps[0,1]),rotation_microrad_yr=float(rot),principal_min=float(principal[0]),principal_max=float(principal[1]),rms_velocity_residual_mm_yr=float(np.sqrt(np.mean(res**2))),condition=float(np.linalg.cond(A)))
def dem_grid(raw):
    data=records(raw,["latitude","longitude","elevation_m"])
    vals={}
    for r in data:
        lat,lon=point(r);key=(lat,lon)
        if key in vals:raise ValueError("Duplicate grid cell")
        vals[key]=number(r["elevation_m"])
    ys=np.array(sorted({p[0] for p in vals}));xs=np.array(sorted({p[1] for p in vals}))
    if len(ys)<2 or len(xs)<2 or len(vals)!=len(ys)*len(xs):raise ValueError("DEM must be a complete rectangular coordinate grid")
    if not np.allclose(np.diff(ys),np.diff(ys)[0],rtol=1e-4,atol=1e-8) or not np.allclose(np.diff(xs),np.diff(xs)[0],rtol=1e-4,atol=1e-8):raise ValueError("Grid spacing must be regular")
    return ys,xs,np.array([[vals[y,x] for x in xs] for y in ys])
def points_layer(rows,name,fields,color="#79d0bc",provenance="Operator import"):
    # Separate fields for each attribute; no unlabeled unit conversions.
    return dict(name=name,color=color,provenance=provenance,features=[dict(type="Feature",geometry=dict(type="Point",coordinates=[r["lon"],r["lat"]]),properties={k:r[k] for k in fields if k in r}) for r in rows])
def terrain_statistics(y,x,z):
    dy=np.diff(y)[0]*111195;dx=np.diff(x)[0]*111195*np.cos(np.deg2rad(y.mean()))
    gy,gx=np.gradient(z,dy,dx)
    slope=np.rad2deg(np.arctan(np.hypot(gx,gy)))
    return dict(cells=int(z.size),min_m=float(z.min()),max_m=float(z.max()),median_m=float(np.median(z)),median_slope_deg=float(np.median(slope)),north=float(y[-1]),south=float(y[0]),west=float(x[0]),east=float(x[-1]))

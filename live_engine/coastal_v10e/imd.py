"""Authorized normalized IMD-style CSV and NetCDF import, date slice only."""
import io,math
import numpy as np
import pandas as pd
MAX=100000
def validate(df):
    required={"latitude","longitude","rain_mm"}
    if not required<=set(df.columns) or len(df)<1 or len(df)>MAX:raise ValueError("Expected latitude,longitude,rain_mm; 1–100,000 cells")
    a=df[list(sorted(required))].copy()
    for k in a:a[k]=pd.to_numeric(a[k],errors="raise")
    if not np.isfinite(a[["latitude","longitude"]]).all().all() or not a.latitude.between(-90,90).all() or not a.longitude.between(-180,180).all():raise ValueError("Invalid WGS84 coordinates")
    if a.duplicated(["latitude","longitude"]).any() or np.isinf(a.rain_mm).any() or (a.rain_mm.dropna()<0).any():raise ValueError("Duplicates or invalid rainfall. Normalize fill values to blanks.")
    if not a.rain_mm.notna().any():raise ValueError("No finite rainfall cells")
    return a
def csv_grid(raw):
    if len(raw)>12_000_000:raise ValueError("CSV limit 12 MB")
    return validate(pd.read_csv(io.BytesIO(raw),nrows=MAX+1))
def open_nc(raw):
    if len(raw)>100_000_000:raise ValueError("NetCDF limit 100 MB")
    from netCDF4 import Dataset
    return Dataset("inmemory.nc",mode="r",memory=raw)
def inventory(raw):
    with open_nc(raw) as f:
        return [{"name":k,"dimensions":list(v.dimensions),"shape":list(v.shape),"units":str(getattr(v,"units","")),"calendar":str(getattr(v,"calendar",""))} for k,v in f.variables.items()]
def nc_grid(raw,var,lat,lon,time,index,stride):
    from netCDF4 import num2date
    if not 1<=stride<=20:raise ValueError("Stride 1–20")
    with open_nc(raw) as f:
        if not all(k in f.variables for k in (var,lat,lon,time)):raise ValueError("Variable not found")
        y,x,t,v=[f.variables[k] for k in (lat,lon,time,var)]
        if any(len(a.dimensions)!=1 for a in (y,x,t)) or len(set([y.dimensions[0],x.dimensions[0],t.dimensions[0]]))!=3 or len(v.dimensions)!=3 or set(v.dimensions)!={y.dimensions[0],x.dimensions[0],t.dimensions[0]}:raise ValueError("Require 1-D lat/lon/time and rainfall with exactly these dimensions")
        if not 0<=index<len(t) or (math.ceil(len(y)/stride)*math.ceil(len(x)/stride)>MAX):raise ValueError("Date index or sampled grid size invalid")
        if str(getattr(v,"units","")).strip().lower() not in ("mm","millimeter","millimetre","millimeters","millimetres"):raise ValueError("Rainfall units must explicitly be mm")
        if str(getattr(y,"units","")).strip().lower() not in ("degrees_north","degree_north","degrees_n","degree_n") or str(getattr(x,"units","")).strip().lower() not in ("degrees_east","degree_east","degrees_e","degree_e"):raise ValueError("Require geographic coordinates in degrees_north/degrees_east")
        cal=str(getattr(t,"calendar","standard"))
        if cal not in ("standard","gregorian","proleptic_gregorian"):raise ValueError("Unsupported time calendar")
        decoded=num2date(t[index],t.units,calendar=cal)
        vals=v[tuple(index if k==t.dimensions[0] else slice(None,None,stride) for k in v.dimensions)]
        remaining=[k for k in v.dimensions if k!=t.dimensions[0]]
        if remaining!=[y.dimensions[0],x.dimensions[0]]:vals=vals.T
        yy,xx=np.meshgrid(np.ma.asarray(y[::stride],dtype=float).filled(np.nan),np.ma.asarray(x[::stride],dtype=float).filled(np.nan),indexing="ij")
        z=np.ma.asarray(vals,dtype=float).filled(np.nan)
        return validate(pd.DataFrame({"latitude":yy.ravel(),"longitude":xx.ravel(),"rain_mm":z.ravel()})),decoded.isoformat(),{"units":str(v.units),"calendar":cal,"time_units":str(t.units),"selected_stride":stride}

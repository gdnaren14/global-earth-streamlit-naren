"""Canonical global cell-centered grid; nearest neighbor with native coverage mask."""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import hashlib, json, os, tempfile, re
import numpy as np
from ..cams_catalog import SPECIES,COLUMN_FIELDS,COMPOSITION_FIELDS
from ..marine_catalog import FIELDS as OCEAN_CATALOG,OCEAN_FIELDS
from .. import hydro_catalog as HYDRO

FIELDS = {
    "u10": ("m/s", "10 m eastward wind"),
    "v10": ("m/s", "10 m northward wind"),
    "wind": ("m/s", "10 m wind speed"),
    "temperature": ("°C", "2 m air temperature"),
    "wave": ("m", "Significant wave height"),
    "pm25": ("µg/m³", "Near-surface PM2.5"),
    "pm10": ("µg/m³", "Near-surface PM10"),
    "rainfall": ("mm/h", "Model precipitation rate"),
    "clouds": ("%", "Total cloud cover"),
    "pressure": ("hPa", "Mean sea-level pressure"),
    "ocean_u": ("m/s", "Ocean eastward current"),
    "ocean_v": ("m/s", "Ocean northward current"),
    "ocean_speed": ("m/s", "Ocean current speed"),
}
FIELDS.update({k:(v.units,v.label) for k,v in SPECIES.items()})
FIELDS.update({k:(v.unit,v.label) for k,v in OCEAN_CATALOG.items()})
FIELDS.update({k:(v.unit,v.label) for k,v in HYDRO.FIELDS.items()})
MAX_CELLS=1_100_000

def iso(t):
    d=datetime.fromisoformat(str(t).replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("UTC offset required")
    return d.astimezone(timezone.utc).isoformat().replace("+00:00","Z")

def utc_now(): return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def target_axes(resolution):
    r=float(resolution)
    if not np.isfinite(r) or r<0.25 or r>5 or not np.isclose(180/r,round(180/r)):
        raise ValueError("Resolution must divide 180 degrees and be in 0.25–5 degrees")
    ny=round(180/r);nx=2*ny
    return -180+(np.arange(nx)+0.5)*r, -90+(np.arange(ny)+0.5)*r

def _regular(x):
    if x.size<2 or not np.isfinite(x).all(): raise ValueError("Invalid coordinate axis")
    d=np.diff(x)
    if np.any(d<=0) or not np.allclose(d,d[0],rtol=1e-5,atol=5e-5):
        raise ValueError("Regular 1D grid required")
    return float(d[0])

def normalize_axes(lon,lat,values):
    x=np.asarray(lon,float);y=np.asarray(lat,float);a=np.array(values,float,copy=True)
    if x.ndim!=1 or y.ndim!=1 or a.shape!=(len(y),len(x)):
        raise ValueError("Expected [latitude,longitude] 2D array")
    if a.size>4_000_000 or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Invalid/oversize native grid")
    if np.any((y < -90-1e-6)|(y>90+1e-6)) or np.any(np.isinf(a)):
        raise ValueError("Invalid latitude or infinite values")
    x=(x+180)%360-180
    ix=np.argsort(x);iy=np.argsort(y)
    x,y,a=x[ix],y[iy],a[np.ix_(iy,ix)]
    # Permit duplicated cyclic endpoint only if values agree, including masks.
    keep=np.ones(len(x),bool)
    for k in np.where(np.isclose(np.diff(x),0,atol=1e-7))[0]:
        if not np.allclose(a[:,k],a[:,k+1],equal_nan=True):
            raise ValueError("Duplicate longitude with conflicting values")
        keep[k+1]=False
    x,a=x[keep],a[:,keep]
    dx,dy=_regular(x),_regular(y)
    if not np.isclose(dx*len(x),360,atol=1e-3):
        raise ValueError("Regional/non-periodic longitudes not supported")
    return x,y,a,dx,dy

def resample(lon,lat,values,resolution=1.0,allow_partial_lat=False):
    x,y,a,dx,dy=normalize_axes(lon,lat,values)
    if not allow_partial_lat and (y[0]-dy/2>-89.9 or y[-1]+dy/2<89.9):
        raise ValueError("Expected global latitude coverage")
    tx,ty=target_axes(resolution)
    # nearest source cell, using periodic longitude; no cross-mask interpolation
    i=np.floor(((tx-x[0])%360)/dx+0.5).astype(int)%len(x)
    j=np.floor((ty-y[0])/dy+0.5).astype(int)
    outside=(ty<y[0]-dy/2-1e-6)|(ty>y[-1]+dy/2+1e-6)
    out=a[np.ix_(np.clip(j,0,len(y)-1),i)].copy()
    out[outside,:]=np.nan
    return tx,ty,out.astype(np.float32)

def convert(field, array, units):
    u=str(units).lower().replace(" ","").replace("**","^").replace("−","-")
    a=np.asarray(array,float).copy()
    if field in ("u10","v10","wind","ocean_u","ocean_v","ocean_speed"):
        if u not in ("m/s","ms^-1","ms-1"):raise ValueError("Unrecognized wind units: "+str(units))
    elif field=="temperature" or (field in OCEAN_CATALOG and OCEAN_CATALOG[field].unit=="°C"):
        if u in ("k","kelvin"):a-=273.15
        elif u not in ("°c","degc","c","celsius","degree_celsius","degreescelsius","degrees_c","degree_c","degrees_celsius"):raise ValueError("Unrecognized temperature unit")
    elif field in OCEAN_CATALOG and OCEAN_CATALOG[field].unit=="PSU":
        if u not in ("psu","1","0.001","1e-3","dimensionless"):raise ValueError("Expected practical salinity scale, not absolute salinity g/kg")
    elif field in ("ocean_ssh","ocean_mld"):
        if u not in ("m","meter","metre","meters","metres"):raise ValueError("Expected ocean height/thickness in metres")
    elif field=="ocean_ice":
        if u in ("1","fraction","dimensionless","(0-1)","~"):a*=100
        elif u not in ("%","percent","percentage"):raise ValueError("Expected sea ice area fraction")
    elif field=="wave":
        if u not in ("m","metre","meter"):raise ValueError("Unrecognized wave unit")
    elif field in ("pm25","pm10"):
        if u in ("kgm^-3","kgm-3","kg/m^3","kg/m3"):a*=1e9
        elif u not in ("µg/m³","μg/m³","ug/m3","ugm-3","ugm^-3","µgm^-3"):raise ValueError("Unrecognized PM unit")
    elif field in COLUMN_FIELDS:
        if u in ("kgm^-2","kgm-2","kg/m^2","kg/m2"):a*=1e6
        elif u not in ("mg/m²","mg/m2","mg/m^2","mgm^-2","mgm-2"):raise ValueError("Column mass requires mass per area; cannot convert volume concentration or mixing ratio")
    elif field=="aod550":
        if u not in ("~","1","dimensionless","(0-1)","numeric"):raise ValueError("Aerosol optical depth must be dimensionless")
    elif field=="rainfall":
        if u in ("kgm^-2s^-1","kgm-2s-1","kg/m^2/s","kg/m2/s"):a*=3600
        elif u not in ("mm/h","mmh-1","mmh^-1"):raise ValueError("Unrecognized rainfall rate units")
    elif field=="clouds":
        if u in ("1","(0-1)","fraction"):a*=100
        elif u not in ("%","percent","percentage"):raise ValueError("Unrecognized cloud cover units")
    elif field=="pressure":
        if u in ("pa","pascal","pascals"):a/=100
        elif u not in ("hpa","mb","mbar"):raise ValueError("Unrecognized pressure units")
    else: raise ValueError("Unknown field")
    return a

@dataclass
class Snapshot:
    field:str
    lon:np.ndarray
    lat:np.ndarray
    values:np.ndarray
    meta:dict
    def validate(self):
        if self.field not in FIELDS:raise ValueError("Unsupported field")
        if self.meta.get("kind") not in (("model","synthetic","observation") if self.field in HYDRO.HYDRO_FIELDS else ("model","synthetic")):raise ValueError("Explicit data mode required")
        if self.meta.get("units")!=FIELDS[self.field][0]:raise ValueError("Incorrect normalized units")
        for k in ("source","product","retrieved_at","resampling","raw_sha256"):
            if not self.meta.get(k):raise ValueError("Missing metadata: "+k)
        iso(self.meta["retrieved_at"])
        if self.field in HYDRO.HYDRO_FIELDS:HYDRO.validate_meta(self.field,self.meta)
        elif self.meta["kind"]=="model":
            daily=self.field in OCEAN_FIELDS and self.meta.get("time_semantics")=="daily_mean"
            if not self.meta.get("valid_time"):raise ValueError("Missing model valid_time")
            valid=iso(self.meta["valid_time"])
            if not daily and not self.meta.get("run_time"):raise ValueError("Missing model run_time")
            if self.meta.get("run_time") and datetime.fromisoformat(iso(self.meta["run_time"]).replace("Z","+00:00"))>datetime.fromisoformat(valid.replace("Z","+00:00")):raise ValueError("Valid time precedes run")
            if daily and self.meta.get("provider_day")!=valid[:10]:raise ValueError("Daily ocean provider date mismatch")
            if not re.fullmatch("[0-9a-f]{64}",str(self.meta["raw_sha256"])):
                raise ValueError("Model snapshot requires raw file hash")
        x=np.asarray(self.lon,float);y=np.asarray(self.lat,float);a=np.asarray(self.values)
        if x.ndim!=1 or y.ndim!=1 or a.shape!=(len(y),len(x)) or a.size>MAX_CELLS:
            raise ValueError("Invalid snapshot dimensions")
        dx,dy=_regular(x),_regular(y)
        if not (np.isclose(dx,dy) and np.allclose([x[0]-dx/2,x[-1]+dx/2,y[0]-dy/2,y[-1]+dy/2],[-180,180,-90,90],atol=1e-5)):
            raise ValueError("Expected global cell-centered grid")
        if not np.isclose(float(self.meta.get("grid_resolution_deg",0)),dx):raise ValueError("Resolution metadata mismatch")
        if np.isinf(a).any() or not np.isfinite(a).any():raise ValueError("No finite values or infinity")
        if (self.field in ("wind","wave","rainfall","clouds","pressure","ocean_speed") or self.field in COMPOSITION_FIELDS or self.field in ("ocean_mld","ocean_ice") or (self.field in OCEAN_CATALOG and OCEAN_CATALOG[self.field].unit=="PSU")) and np.nanmin(a)<0:raise ValueError("Negative physical magnitude")
        if self.field in ("clouds","ocean_ice") and np.nanmax(a)>100.0001:raise ValueError("Cloud fraction exceeds 100%")
        if self.field in HYDRO.HYDRO_FIELDS:HYDRO.validate_values(self.field,a)
        return self

def snapshot(field,lon,lat,values,units,meta,resolution=1.0):
    a=convert(field,values,units)
    if field in COMPOSITION_FIELDS and np.any(a[np.isfinite(a)]<0):raise ValueError("Negative native composition magnitude")
    x,y,z=resample(lon,lat,a,resolution,allow_partial_lat=field=="wave" or field in OCEAN_FIELDS)
    return Snapshot(field,x,y,z,{**meta,"units":FIELDS[field][0],
        "native_units":units,"grid_resolution_deg":float(resolution),
        "resampling":"nearest source cell; periodic longitude; no interpolation across missing cells"}).validate()

def aligned_wind(u,v):
    u.validate(); v.validate()
    if u.field!="u10" or v.field!="v10":raise ValueError("Expected u10 and v10")
    if not np.array_equal(u.lon,v.lon) or not np.array_equal(u.lat,v.lat):
        raise ValueError("Wind grids differ")
    for k in ("kind","source","product","run_time","valid_time"):
        if u.meta.get(k)!=v.meta.get(k):raise ValueError("Wind provenance/time mismatch: "+k)
    mask=np.isfinite(u.values)&np.isfinite(v.values)
    speed=np.where(mask,np.hypot(u.values,v.values),np.nan).astype(np.float32)
    meta={**u.meta,"units":"m/s","native_units":"m/s",
          "derived":"sqrt(u10^2+v10^2)","component_sha256":[u.meta["raw_sha256"],v.meta["raw_sha256"]]}
    return Snapshot("wind",u.lon,u.lat,speed,meta).validate()

def direction_from(u,v):
    a,b=np.asarray(u),np.asarray(v)
    return np.where(np.hypot(a,b)>0,np.degrees(np.arctan2(-a,-b))%360,np.nan)

def save(s,path):
    s.validate();p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent,suffix=".npz");os.close(fd)
    try:
        np.savez_compressed(tmp,field=np.array(s.field),lon=s.lon,lat=s.lat,
            values=s.values.astype(np.float32),meta=np.array(json.dumps(s.meta,allow_nan=False)))
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return p

def load(path):
    with np.load(path,allow_pickle=False) as z:
        if set(z.files)!={"field","lon","lat","values","meta"}:raise ValueError("Unknown snapshot schema")
        return Snapshot(str(z["field"].item()),z["lon"],z["lat"],z["values"],json.loads(str(z["meta"].item()))).validate()

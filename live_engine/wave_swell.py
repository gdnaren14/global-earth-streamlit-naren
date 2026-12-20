"""Independent, time-coherent, ocean-masked NOAA GFS-Wave snapshots."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import hashlib,json,os,tempfile,re
import numpy as np
from .wave_swell_download import SPECS,cycle_time,url,download

ROOT=Path(__file__).resolve().parents[1]/"data"/"wave_swell"
KEYS=tuple(SPECS.values())
NUMBER={3:"height",11:"primary_period",10:"primary_direction",5:"wind_wave_height",6:"wind_wave_period",4:"wind_wave_direction",8:"height",9:"period",7:"direction"}
LABELS={"height":"Combined significant wave height","primary_period":"Primary wave mean period","primary_direction":"Primary wave direction (from)","wind_wave_height":"Wind-wave significant height","wind_wave_period":"Wind-wave mean period","wind_wave_direction":"Wind-wave direction (from)"}
for i in (1,2,3):
    for suffix,label in (("height","significant height"),("period","mean period"),("direction","direction (from)")):LABELS[f"swell{i}_{suffix}"]=f"Swell partition {i} {label}"
def unit(k):return "° true" if k.endswith("direction") else ("s" if k.endswith("period") else "m")
def stamp(t):return t.astimezone(timezone.utc).isoformat().replace("+00:00","Z")
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def axes(res=1.0):
    r=float(res)
    if not np.isfinite(r) or not .25<=r<=5 or not np.isclose(180/r,round(180/r)):raise ValueError("Grid spacing must divide 180, 0.25°–5°")
    return -180+(np.arange(round(360/r))+.5)*r,-90+(np.arange(round(180/r))+.5)*r
def direction_to_vector(from_deg):
    a=np.deg2rad(np.asarray(from_deg)+180)
    return np.sin(a),np.cos(a)
def native_key(discipline,category,number,surface,level):
    if (discipline,category)!=(10,0) or number not in NUMBER:raise ValueError("Unexpected GRIB wave parameter")
    if number in (7,8,9):
        if surface!=241 or level not in (1,2,3):raise ValueError("Invalid swell partition level")
        return f"swell{level}_{NUMBER[number]}"
    if surface!=1:raise ValueError("Expected surface wave variable")
    return NUMBER[number]

def validate(fields,meta,x,y):
    if set(fields)!=set(KEYS):raise ValueError("Incomplete 15-field bundle")
    cycle,lead=meta["cycle"],meta["lead"]
    if meta.get("kind")!="model" or meta.get("source")!="NOAA NCEP GFS-Wave" or meta.get("source_url")!=url(cycle,lead) or not re.fullmatch("[a-f0-9]{64}",meta.get("raw_sha256","")):raise ValueError("Missing provider provenance")
    if meta.get("run_time")!=stamp(cycle_time(cycle)) or meta.get("valid_time")!=stamp(cycle_time(cycle)+timedelta(hours=lead)):raise ValueError("Run/valid time mismatch")
    a,b=axes(meta["resolution_deg"])
    if not np.array_equal(a,x) or not np.array_equal(b,y):raise ValueError("Invalid global cell-centered axes")
    wet=np.isfinite(fields["height"])
    if not wet.any() or wet.all():raise ValueError("Expected provider ocean mask and valid wave cells")
    for k,v in fields.items():
        if v.shape!=wet.shape or np.isinf(v).any() or np.any(np.isfinite(v)&~wet):raise ValueError("Invalid shape or values outside provider coverage")
        f=v[np.isfinite(v)]
        if len(f)==0:continue # a partition may be absent
        if np.any(f<0) or (k.endswith("direction") and np.any(f>=360)):raise ValueError("Negative wave quantity or invalid direction")
        if k.endswith("direction") or k.endswith("period"):
            hkey="height" if k.startswith("primary_") else k.rsplit("_",1)[0]+"_height"
            if np.any(np.isfinite(v)&(~np.isfinite(fields[hkey])|(fields[hkey]<=0))):raise ValueError("Direction/period exists for missing or zero height")
    return fields

def decode(path,cycle,lead,resolution=1.0):
    import eccodes as ec
    p=Path(path)
    if p.stat().st_size>35*1024*1024:raise ValueError("Raw input exceeds budget")
    x,y=axes(resolution);field={};geometry=None;ix=None
    run=cycle_time(cycle);valid=run+timedelta(hours=lead)
    with p.open("rb") as f:
        while (g:=ec.codes_grib_new_from_file(f)) is not None:
            try:
                get=lambda k:ec.codes_get(g,k)
                num=get("parameterNumber");surface=ec.codes_get_long(g,"typeOfFirstFixedSurface")
                level=int(get("level")) if surface==241 else 0
                key=native_key(get("discipline"),get("parameterCategory"),num,surface,level)
                if key in field:raise ValueError("Duplicate GRIB field")
                if get("centre")!="kwbc" or get("edition")!=2 or get("gridType")!="regular_ll" or get("stepType")!="instant":raise ValueError("Expected instantaneous NCEP GRIB2 wave grid")
                for actual,expected in ((get("dataDate"),int(run.strftime("%Y%m%d"))),(get("dataTime"),int(run.strftime("%H%M"))),(get("validityDate"),int(valid.strftime("%Y%m%d"))),(get("validityTime"),int(valid.strftime("%H%M")))):
                    if actual!=expected:raise ValueError("Unexpected time")
                current=tuple(get(k) for k in ("Ni","Nj","latitudeOfFirstGridPointInDegrees","longitudeOfFirstGridPointInDegrees","latitudeOfLastGridPointInDegrees","longitudeOfLastGridPointInDegrees","iDirectionIncrementInDegrees","jDirectionIncrementInDegrees","scanningMode"))
                if current[:2]!=(1440,721) or not np.allclose(current[6:8],.25):raise ValueError("Expected 0.25 degree native grid")
                native_unit=str(get("units")).lower().replace(" ","")
                if (key.endswith("direction") and native_unit not in ("degree","degrees","deg","degreetrue","degreestrue")) or (key.endswith("period") and native_unit not in ("s","second","seconds")) or (key.endswith("height") and native_unit not in ("m","metre","meter")):raise ValueError(f"Unexpected units {key}: {native_unit}")
                if geometry is None:
                    geometry=current
                    nx=np.asarray(ec.codes_get_array(g,"longitudes"));ny=np.asarray(ec.codes_get_array(g,"latitudes"))
                    if len(nx)!=1440*721 or not np.isfinite(nx).all() or not np.isfinite(ny).all():raise ValueError("Invalid native coordinates")
                    nx_i=np.rint((nx%360)*4).astype(int)%1440;ny_i=np.rint((ny+90)*4).astype(int)
                    if np.max(np.abs(nx%360-nx_i/4))>1e-3 or np.max(np.abs(ny+90-ny_i/4))>1e-3 or ny_i.min()!=0 or ny_i.max()!=720:raise ValueError("Unexpected grid axis positions")
                    idx=ny_i*1440+nx_i
                    if len(np.unique(idx))!=len(idx):raise ValueError("Duplicate coordinates")
                    inverse=np.empty(len(idx),dtype=int);inverse[idx]=np.arange(len(idx))
                    xi=np.floor((x%360)*4+.5).astype(int)%1440;yi=np.clip(np.floor((y+90)*4+.5).astype(int),0,720)
                    ix=inverse[yi[:,None]*1440+xi[None,:]]
                elif current!=geometry:raise ValueError("Native grid geometry mismatch")
                v=np.asarray(ec.codes_get_array(g,"values"),float)
                if len(v)!=1440*721:raise ValueError("Native value shape mismatch")
                if get("bitmapPresent"):v[~np.asarray(ec.codes_get_array(g,"bitmap"),bool)]=np.nan
                elif get("numberOfMissing"):v[v==get("missingValue")]=np.nan
                if np.isinf(v).any():raise ValueError("Infinite native data")
                a=v[ix].astype(np.float32)
                if key.endswith("direction"):
                    if np.any(np.isfinite(a)&((a<0)|(a>360))):raise ValueError("Invalid native direction")
                    a=np.where(a==360,0,a)
                field[key]=a
            finally:ec.codes_release(g)
    if set(field)!=set(KEYS):raise ValueError("Missing decoded parameters")
    wet=np.isfinite(field["height"])
    for k,a in field.items():
        a[~wet]=np.nan
        if k.endswith(("direction","period")):
            hkey="height" if k.startswith("primary_") else k.rsplit("_",1)[0]+"_height"
            a[~np.isfinite(field[hkey])|(field[hkey]<=0)]=np.nan
    meta={"kind":"model","source":"NOAA NCEP GFS-Wave","source_url":url(cycle,lead),"cycle":cycle,"lead":lead,"run_time":stamp(run),"valid_time":stamp(valid),"retrieved_at":stamp(datetime.now(timezone.utc)),"raw_sha256":sha(p),"native_resolution_deg":.25,"native_shape":[721,1440],"resolution_deg":float(resolution),"resampling":"nearest source cell; no land-mask filling or cross-coast interpolation; 360° normalized to 0°"}
    return x,y,validate(field,meta,x,y),meta

def publish(root,bundles):
    """Atomic manifest only after every lead validates; immutable hashed archives."""
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    if not bundles:raise ValueError("Empty bundle")
    cycle=bundles[0][3]["cycle"];entries={}
    for x,y,fields,m in bundles:
        validate(fields,m,x,y)
        if m["cycle"]!=cycle or m["lead"] in entries or m["resolution_deg"]!=bundles[0][3]["resolution_deg"]:raise ValueError("Mixed cycle, repeated lead, or resolution mismatch")
        fd,tmp=tempfile.mkstemp(dir=root,suffix=".npz");os.close(fd)
        try:
            np.savez_compressed(tmp,lon=x,lat=y,meta=np.array(json.dumps(m)),**fields)
            h=sha(tmp);name=f"f{m['lead']:03}_{h[:16]}.npz";os.replace(tmp,root/name)
            entries[m["lead"]]={"file":name,"sha256":h,"meta":m}
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    manifest={"schema":1,"cycle":cycle,"frames":entries,"published_at":stamp(datetime.now(timezone.utc))}
    fd,tmp=tempfile.mkstemp(dir=root,suffix=".json")
    try:
        with os.fdopen(fd,"w") as f:json.dump(manifest,f,indent=2,allow_nan=False)
        os.replace(tmp,root/"manifest.json")
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return manifest
def load(root):
    root=Path(root).resolve();m=json.loads((root/"manifest.json").read_text())
    if m.get("schema")!=1 or not m.get("frames"):raise ValueError("Invalid manifest")
    out={}
    for lead,e in sorted(m["frames"].items(),key=lambda x:int(x[0])):
        p=(root/e["file"]).resolve()
        if root not in p.parents or not p.is_file() or sha(p)!=e["sha256"]:raise ValueError("Invalid path or snapshot checksum")
        with np.load(p,allow_pickle=False) as f:
            if set(f.files)!={"lon","lat","meta",*KEYS}:raise ValueError("Invalid NPZ schema")
            x,y=f["lon"],f["lat"];fields={k:f[k] for k in KEYS};meta=json.loads(str(f["meta"].item()))
        if meta!=e["meta"] or meta["cycle"]!=m["cycle"] or meta["lead"]!=int(lead):raise ValueError("Manifest mismatch")
        out[int(lead)]=(x,y,validate(fields,meta,x,y),meta)
    if len({v[3]["resolution_deg"] for v in out.values()})!=1:raise ValueError("Mixed grid")
    return out,m
def fetch(cycle,leads=(0,12),root=ROOT/"latest",resolution=1):
    with tempfile.TemporaryDirectory() as d:
        bundles=[]
        for lead in leads:
            p=Path(d)/f"f{lead:03}.grib2";download(cycle,lead,p)
            bundles.append(decode(p,cycle,lead,resolution))
        return publish(root,bundles)
def latest_candidates(now=None):
    d=(now or datetime.now(timezone.utc))-timedelta(hours=7)
    d=d.replace(hour=d.hour//6*6,minute=0,second=0,microsecond=0)
    return [(d-timedelta(hours=6*i)).strftime("%Y%m%d%H") for i in range(4)]
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument("cmd",choices=("fetch","status"));p.add_argument("--cycle");p.add_argument("--leads",nargs="+",type=int,default=[0,12]);p.add_argument("--root",type=Path,default=ROOT/"latest");p.add_argument("--resolution",type=float,default=1)
    a=p.parse_args()
    if a.cmd=="status":print(json.dumps(load(a.root)[1],indent=2));return
    if len(set(a.leads))!=len(a.leads):p.error("Duplicate leads")
    if a.cycle:print(json.dumps(fetch(a.cycle,a.leads,a.root,a.resolution),indent=2));return
    for cycle in latest_candidates():
        try:
            print(json.dumps(fetch(cycle,a.leads,a.root,a.resolution),indent=2));return
        except Exception as e:print(f"Cycle {cycle} unavailable or invalid: {e}",flush=True)
    raise SystemExit("No validated cycle; keeping prior manifest")
if __name__=="__main__":main()

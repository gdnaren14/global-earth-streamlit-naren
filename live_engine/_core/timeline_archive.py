"""Immutable frame stores and an atomic, checksum-verified timeline index.

The archive is one series per directory. A writer stages an entire generation,
then publishes its index. Readers that already opened an old index remain valid.
"""
from datetime import datetime, timedelta
import hashlib,json,re,tempfile,shutil
from pathlib import Path
import numpy as np
from ._core.grid import iso,sha256,utc_now,FIELDS,target_axes
from ._core.store import atomic_bytes,publish,manifest,read_field
from .data_validator import validate_store
from .marine_catalog import OCEAN_FIELDS
from .hydro_catalog import HYDRO_FIELDS
from ._core.render import VISIBLE

MAX_FRAMES=25
MODES={"forecast","history","ocean_daily"}
FRAME_PATH=re.compile(r"generations/[0-9a-f]{64}/frame_[0-9]{3}/manifest\.json\Z")
DIGEST=re.compile(r"[0-9a-f]{64}\Z")
def dt(v):return datetime.fromisoformat(iso(v).replace("Z","+00:00"))
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def hashbytes(b):return hashlib.sha256(b).hexdigest()
def validate_fields(fields,mode,kind):
    if not fields:raise ValueError("No frame fields")
    if set(fields)&set(HYDRO_FIELDS):raise ValueError("Hydrology period archives use the dedicated hydrological viewer")
    if not set(fields)&set(VISIBLE):raise ValueError("No displayable fields")
    if any(k!=s.field for k,s in fields.items()):raise ValueError("Mismatched frame field")
    for s in fields.values():s.validate()
    if {s.meta["kind"] for s in fields.values()}!={kind}:raise ValueError("Mixed data mode")
    times={iso(s.meta["valid_time"]) for s in fields.values()}
    runs={iso(s.meta["run_time"]) if s.meta.get("run_time") else None for s in fields.values()}
    if len(times)!=1 or len(runs)!=1:raise ValueError("Mixed frame times")
    valid=next(iter(times));run=next(iter(runs))
    if mode=="ocean_daily":
        if not set(fields)<=set(OCEAN_FIELDS) or any(s.meta.get("time_semantics")!="daily_mean" or s.meta.get("provider_day")!=valid[:10] for s in fields.values()):raise ValueError("Expected daily Marine fields")
    else:
        if set(fields)&set(OCEAN_FIELDS) or not run or dt(run)>dt(valid):raise ValueError("Expected atmospheric model cycle")
        if mode=="history" and run!=valid:raise ValueError("History mode accepts lead-zero snapshots only")
    ref=next(iter(fields.values()))
    if any(not np.array_equal(ref.lon,s.lon) or not np.array_equal(ref.lat,s.lat) for s in fields.values()):raise ValueError("Mixed frame grids")
    from .vector_field import merge_components
    for speed,u,v in (("wind","u10","v10"),("ocean_speed","ocean_u","ocean_v")):
        if speed in fields:
            if u not in fields or v not in fields or not np.allclose(merge_components(fields[u],fields[v],speed).values,fields[speed].values,equal_nan=True):raise ValueError("Invalid timeline vector pair")
    return valid,run
def signature(fields):
    return {k:{p:s.meta.get(p) for p in ("source","product","dataset_id","units","grid_resolution_deg","time_semantics","actual_depth_m")} for k,s in sorted(fields.items())}
def validate_index(idx):
    if idx.get("schema")!=1 or idx.get("kind") not in ("model","synthetic") or idx.get("mode") not in MODES:raise ValueError("Unsupported timeline schema")
    rows=idx.get("frames");sig=idx.get("fields");cadence=idx.get("cadence_hours")
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_FRAMES or not isinstance(sig,dict) or not sig:raise ValueError("Frame count or fields invalid")
    if isinstance(cadence,bool) or not isinstance(cadence,int) or not 1<=cadence<=168:raise ValueError("Cadence must be 1–168 whole hours")
    if not set(sig)&set(VISIBLE):raise ValueError("No renderable field")
    if any(k not in FIELDS or not isinstance(v,dict) or v.get("units")!=FIELDS[k][0] for k,v in sig.items()):raise ValueError("Invalid field catalogue")
    sizes=[]
    for v in sig.values():
        x,y=target_axes(v["grid_resolution_deg"]);sizes.append(len(x)*len(y))
    if len(rows)*sum(sizes)>32_000_000:raise ValueError("Archive exceeds 32 million cell budget")
    if idx["mode"]=="ocean_daily" and cadence!=24:raise ValueError("Daily ocean cadence must be 24 h")
    last=None;run0=rows[0].get("run")
    paths=set(); generations=set()
    for i,row in enumerate(rows):
        valid=iso(row["valid"]);run=iso(row["run"]) if row.get("run") else None
        if valid!=row["valid"] or run!=row.get("run"):raise ValueError("Noncanonical UTC")
        if run and dt(run)>dt(valid):raise ValueError("Run after valid")
        if idx["mode"]=="forecast" and (not run or run!=run0):raise ValueError("Forecast series must use one run")
        if idx["mode"]=="history" and valid!=run:raise ValueError("History frame is not lead-zero")
        if last is not None:
            gap=(dt(valid)-dt(last)).total_seconds()/3600
            if gap<=0 or gap%cadence:raise ValueError("Unordered, duplicate or off-cadence valid time")
        path=row["manifest"]
        if not FRAME_PATH.fullmatch(path) or path in paths or not path.endswith(f"/frame_{i:03d}/manifest.json") or not DIGEST.fullmatch(row["sha256"]):raise ValueError("Invalid frame manifest reference")
        paths.add(path);generations.add(path.split("/")[1]);last=valid
    if len(generations)!=1:raise ValueError("Mixed archive generations")
    return idx
def write_series(root,frames,mode,cadence_hours,kind="model"):
    if mode not in MODES or kind not in ("model","synthetic"):raise ValueError("Invalid timeline mode")
    if not 1<=len(frames)<=MAX_FRAMES:raise ValueError("Frame count exceeds limit")
    if sum(s.values.size for fs in frames for s in fs.values())>32_000_000:raise ValueError("Series exceeds 32 million cell budget")
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    if (root/"index.json").exists():
        old=read_index(root)
        if old["kind"]!=kind or old["mode"]!=mode:raise ValueError("Cannot replace series with a different kind/mode")
        if mode=="forecast" and dt(frames[0][next(iter(frames[0]))].meta["run_time"])<dt(old["frames"][0]["run"]):raise ValueError("Older forecast cannot overwrite current series")
    sig=signature(frames[0]);rows=[]
    with tempfile.TemporaryDirectory(dir=root,prefix=".stage-") as tmp:
        stage=Path(tmp);generation=stage/"generation";generation.mkdir()
        for i,fields in enumerate(frames):
            valid,run=validate_fields(fields,mode,kind)
            if signature(fields)!=sig:raise ValueError("Timeline field/source/depth/grid changed")
            folder=generation/f"frame_{i:03d}"
            publish(folder,fields);validate_store(folder)
            rows.append({"valid":valid,"run":run,"sha256":sha256(folder/"manifest.json")})
        gen=hashbytes(canonical(rows))
        for i,row in enumerate(rows):row["manifest"]=f"generations/{gen}/frame_{i:03d}/manifest.json"
        idx=validate_index({"schema":1,"kind":kind,"mode":mode,"cadence_hours":cadence_hours,"fields":sig,"frames":rows,"published_at":utc_now()})
        dest=root/"generations"/gen;dest.parent.mkdir(exist_ok=True)
        if not dest.exists():generation.rename(dest)
        else:
            for p in generation.rglob("*"):
                if p.is_file() and sha256(p)!=sha256(dest/p.relative_to(generation)):raise ValueError("Immutable generation integrity failure")
        # Only this pointer changes. Incomplete generations never become visible.
        atomic_bytes(root/"index.json",canonical(idx))
    return idx
def read_index(root):
    p=Path(root)/"index.json"
    if p.stat().st_size>1_000_000:raise ValueError("Timeline index too large")
    return validate_index(json.loads(p.read_bytes()))
def load_frame(root,idx,i):
    validate_index(idx)
    if isinstance(i,bool) or not isinstance(i,int) or not 0<=i<len(idx["frames"]):raise IndexError("Frame out of range")
    root=Path(root).resolve();row=idx["frames"][i]
    p=(root/row["manifest"]).resolve()
    if root not in p.parents or sha256(p)!=row["sha256"]:raise ValueError("Timeline frame manifest checksum/path mismatch")
    fields=validate_store(p.parent)
    if validate_fields(fields,idx["mode"],idx["kind"])!=(row["valid"],row["run"]) or signature(fields)!=idx["fields"]:raise ValueError("Timeline metadata mismatch")
    return fields
def load_series(root):
    idx=read_index(root)
    return idx,[load_frame(root,idx,i) for i in range(len(idx["frames"]))]
def gaps(idx):
    validate_index(idx)
    return [{"after":a["valid"],"before":b["valid"],"missing":int((dt(b["valid"])-dt(a["valid"])).total_seconds()/3600/idx["cadence_hours"])-1} for a,b in zip(idx["frames"],idx["frames"][1:]) if dt(b["valid"])-dt(a["valid"])>timedelta(hours=idx["cadence_hours"])]
def intervals(idx):
    """For display only, never interpolate missing time slots."""
    validate_index(idx);out=[]
    for row in idx["frames"]:
        start=dt(row["valid"])
        if idx["mode"]=="ocean_daily":start=start.replace(hour=0,minute=0,second=0,microsecond=0)
        end=start+timedelta(hours=idx["cadence_hours"])
        out.append((iso(start),iso(end)))
    return out

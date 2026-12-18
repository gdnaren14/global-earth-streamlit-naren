"""Complete daily marine batch acquisition, import, validation and provenance."""
from pathlib import Path
import hashlib,json,tempfile,os
import numpy as np
from .marine_catalog import OCEAN_FIELDS,LEGACY_FIELDS,DATASETS,TEMPERATURE_FIELDS,SALINITY_FIELDS
from .marine_decode import group_fields,read_netcdf
from . import marine_request as R
from ._core.store import manifest,publish,read_field
from ._core.grid import sha256
from .vector_field import merge_components
ROOT=Path(__file__).resolve().parents[1]
FIXTURE_ROOT=ROOT/"fixtures/marine"
# Filled with exact packaged fixture hashes in release.
KNOWN_SYNTHETIC={"0bc85b139f90503cad7a3f50db699d5662af2caa2921e39bb7437161aa94cef8","885b8aba89a17214ab42d9da6eebfeb1495d36a4a05877c0dd7d2e934304980c","ff5ea1a98dfb577d91cfd141f6f7657b55d5fe6e16a4a9d4a5edf1115356c51f","06610e32ce3b74276de6daa6bb19c4c5565a3ff492603b739752dacdce18f980"}

def reject_fixture(path):
    p=Path(path)
    if FIXTURE_ROOT.resolve() in p.resolve().parents or sha256(p) in KNOWN_SYNTHETIC:raise ValueError("Synthetic marine fixture cannot enter real provider store")

def combine(groups):
    if set(groups)!=set(DATASETS):raise ValueError("Four marine dataset groups required")
    out={}
    for g,fs in groups.items():
        if set(out)&set(fs):raise ValueError("Duplicate marine field")
        out.update(fs)
    if set(out)!=set(OCEAN_FIELDS)-{"ocean_speed"}:raise ValueError("Incomplete marine field batch")
    times={s.meta["valid_time"] for s in out.values()}
    kinds={s.meta["kind"] for s in out.values()}
    if len(times)!=1 or len(kinds)!=1:raise ValueError("Mixed marine timestamp or data mode")
    first=next(iter(out.values()))
    for s in out.values():
        if not np.array_equal(first.lon,s.lon) or not np.array_equal(first.lat,s.lat):raise ValueError("Mixed display grids")
    # All 3D products use the same selected native depth for surface and profile layers.
    for tk,sk in zip(TEMPERATURE_FIELDS,SALINITY_FIELDS):
        if abs(out[tk].meta["actual_depth_m"]-out[sk].meta["actual_depth_m"])>0.05:raise ValueError("Temperature/salinity selected depths disagree")
    for k in ("ocean_u","ocean_v"):
        if abs(out[k].meta["actual_depth_m"]-out["ocean_sst"].meta["actual_depth_m"])>0.05:raise ValueError("Surface and current depth mismatch")
    # Raw file hashes or staged sampled subsets are per dataset, not invented model run times.
    batch=hashlib.sha256(json.dumps({k:out[k].meta["raw_sha256"] for k in sorted(out)},sort_keys=True).encode()).hexdigest()
    out["ocean_speed"]=merge_components(out["ocean_u"],out["ocean_v"],"ocean_speed")
    out["ocean_speed"].meta["native_variable"]="hypot(uo,vo)"
    out["ocean_speed"].meta["interpretation"]="Magnitude of daily mean horizontal velocity components; not mean instantaneous speed or a navigation forecast."
    for s in out.values():s.meta["marine_batch_id"]=batch;s.validate()
    return out

def status(m):
    layers=m.get("layers",{});available=[k for k in OCEAN_FIELDS if k in layers]
    meta=[layers[k]["meta"] for k in available]
    valid={x.get("valid_time") for x in meta};batches={x.get("marine_batch_id") for x in meta}
    return {"available":available,"missing":[k for k in OCEAN_FIELDS if k not in layers],
      "coherent":len(available)==len(OCEAN_FIELDS) and len(valid)==1 and len(batches)==1 and None not in batches and len({x.get("grid_resolution_deg") for x in meta})==1,
      "valid_times":sorted(str(v) for v in valid),"kind":m.get("kind")}

def check_publish(root,fields):
    m=manifest(root)
    if m.get("kind") not in (None,"model"):raise ValueError("Provider data cannot enter synthetic store")
    new=next(iter(fields.values())).meta["valid_time"]
    previous=[m["layers"][k]["meta"]["valid_time"] for k in OCEAN_FIELDS if k in m["layers"]]
    if previous and new<max(previous):raise ValueError("Older marine date cannot replace latest; use a historical root")

def import_files(paths,root,requested_day,resolution=1):
    if set(paths)!=set(DATASETS):raise ValueError("Four input NetCDF files required")
    for p in paths.values():reject_fixture(p)
    fields=combine({g:read_netcdf(p,g,requested_day,resolution) for g,p in paths.items()})
    check_publish(root,fields)
    return publish(root,fields)

def acquire(requested_day,raw_dir,root,resolution=1,opener=None):
    requested_day=R.day(requested_day)
    raw_dir=Path(raw_dir);raw_dir.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=raw_dir,prefix=".marine-") as work:
        groups={}
        for g in DATASETS:
            ds=R.open_group(g,requested_day,opener)
            try:
                if ds.attrs.get("synthetic_fixture"):raise ValueError("Refusing explicitly synthetic source in provider acquisition")
                groups[g]=group_fields(ds,g,requested_day,resolution,stage=Path(work)/(g+".npz"))
            finally:ds.close()
        fields=combine(groups);check_publish(root,fields)
        batch=next(iter(fields.values())).meta["marine_batch_id"][:16]
        dest=raw_dir/(requested_day+"_"+batch);dest.mkdir(exist_ok=True)
        for g in DATASETS:
            os.replace(Path(work)/(g+".npz"),dest/(g+".npz"))
        for s in fields.values():s.meta["raw_filename"]=dest.name+"/"+next(g for g in DATASETS if DATASETS[g][0]==s.meta["dataset_id"])+".npz"
        return publish(root,fields)

def already_current(root,requested_day,resolution):
    m=manifest(root)
    if m.get("kind")!="model" or not status(m)["coherent"]:return False
    try:return all((s:=read_field(root,k,m)).meta["provider_day"]==requested_day and s.meta["grid_resolution_deg"]==resolution for k in OCEAN_FIELDS)
    except (ValueError,KeyError,OSError):return False

def demo_fields(resolution=1):
    return combine({g:read_netcdf(FIXTURE_ROOT/(g+".nc"),g,"2000-01-02",resolution,kind="synthetic") for g in DATASETS})

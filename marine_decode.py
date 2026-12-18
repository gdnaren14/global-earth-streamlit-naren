"""Select exact daily slice and nearest native cells from a rectilinear xarray dataset.

Only target cells and required depths are materialized. Backend chunk transfers may be larger.
"""
import hashlib,json
from pathlib import Path
import numpy as np
from ._core.grid import Snapshot,target_axes,convert,iso,utc_now,sha256
from .marine_catalog import FIELDS,DATASETS,PRODUCT_ID,SOURCE,interpretation
from .marine_request import day

def datetime_value(coord):
    x=np.asarray(coord.values)
    if x.size!=1 or x.dtype.kind!="M" or np.isnat(x.reshape(-1)[0]):raise ValueError("Expected one decoded UTC datetime coordinate")
    return iso(np.datetime_as_string(x.reshape(-1)[0],unit="s")+"Z")

def axis(ds,name):
    if name not in ds.coords or ds[name].dims!=(name,):raise ValueError("1D dimension coordinate required: "+name)
    a=np.asarray(ds[name].values,dtype=float)
    if len(a)<2 or not np.isfinite(a).all():raise ValueError("Invalid axis "+name)
    return a

def sorted_regular(arr,periodic=False):
    values=(arr+180)%360-180 if periodic else arr
    order=np.argsort(values);v=values[order]
    d=np.diff(v)
    spacing=float((v[-1]-v[0])/(len(v)-1))
    if spacing<=0 or np.any(d<=0) or not np.allclose(d,spacing,rtol=2e-4,atol=5e-5):raise ValueError("Expected regular native axes without duplicate seam")
    if periodic and abs(spacing*len(v)-360)>.02:raise ValueError("Expected a full periodic longitude grid")
    return v,order,spacing

def spatial_index(ds,resolution):
    lon=axis(ds,"longitude");lat=axis(ds,"latitude")
    if np.any((lat<-90.0001)|(lat>90.0001)):raise ValueError("Invalid geographic latitude")
    x,ix,dx=sorted_regular(lon,True);y,iy,dy=sorted_regular(lat)
    if y[0]-dy/2>-79.5 or y[-1]+dy/2<89.5:raise ValueError("Expected global marine coverage (at least -80 to 90 latitude)")
    tx,ty=target_axes(resolution)
    i=ix[np.floor(((tx-x[0])%360)/dx+.5).astype(int)%len(x)]
    j=iy[np.clip(np.floor((ty-y[0])/dy+.5).astype(int),0,len(y)-1)]
    outside=(ty<y[0]-dy/2-1e-5)|(ty>y[-1]+dy/2+1e-5)
    native_hash=hashlib.sha256(np.asarray(lon,dtype="<f8").tobytes()+np.asarray(lat,dtype="<f8").tobytes()).hexdigest()
    return tx,ty,i,j,outside,(len(lat),len(lon)),(dy,dx),native_hash

def depth_select(ds,target):
    if "depth" not in ds.coords or ds["depth"].dims!=("depth",):raise ValueError("Expected explicit depth in metres")
    coord=ds["depth"];d=np.asarray(coord.values,float)
    if not len(d) or not np.isfinite(d).all() or np.any(d<0) or len(np.unique(d))!=len(d):raise ValueError("Invalid positive-down depth axis")
    if str(coord.attrs.get("units","")).lower() not in ("m","meter","metre","meters","metres"):raise ValueError("Depth units must be metres")
    if coord.attrs.get("positive","down")!="down":raise ValueError("Depth must be positive down")
    idx=int(np.argmin(abs(d-target)));actual=float(d[idx])
    tolerance=2.0 if target==0 else max(2.0,target*.18)
    if abs(actual-target)>tolerance:raise ValueError(f"No suitable native depth near {target} m")
    return idx,actual

def group_fields(ds,group,requested_day,resolution=1,kind="model",file_digest=None,stage=None):
    """If remote, stage materialized native-cell samples and hash that artifact, never claim full source file hash."""
    if kind=="model" and ds.attrs.get("synthetic_fixture"):raise ValueError("Explicitly synthetic input cannot enter provider store")
    requested_day=day(requested_day)
    if group not in DATASETS:raise ValueError("Unknown marine group")
    if "time" not in ds.coords or ds.time.dims!=("time",):raise ValueError("Expected one time dimension")
    valid=datetime_value(ds.time)
    if valid[:10]!=requested_day:raise ValueError("Provider timestamp differs from requested daily date")
    run=None
    for k in ("forecast_reference_time","run_time"):
        if k in ds.coords:
            run=datetime_value(ds[k]);break
    if run and run>valid:raise ValueError("Run time after valid time")
    tx,ty,ix,iy,outside,nshape,spacing,axis_hash=spatial_index(ds,resolution)
    out={};raw={};metas={}
    for k,s in FIELDS.items():
        if s.group!=group or k=="ocean_speed":continue
        if s.variable not in ds.data_vars:raise ValueError("Missing Marine variable "+s.variable)
        da=ds[s.variable];dims={"time","latitude","longitude"}
        depth=None
        if s.depth_target is not None:
            dims.add("depth")
            di,depth=depth_select(ds,s.depth_target)
        if set(da.dims)!=dims:raise ValueError("Unexpected dimensions for "+s.variable)
        da=da.isel(time=0)
        if depth is not None:da=da.isel(depth=di)
        # Fetch each required native coordinate once; expand duplicate nearest indices in memory.
        jy,jmap=np.unique(iy,return_inverse=True);jx,xmap=np.unique(ix,return_inverse=True)
        da=da.isel(latitude=jy,longitude=jx).transpose("latitude","longitude")
        block=np.asarray(da.values,dtype=float)
        a=block[np.ix_(jmap,xmap)].copy()
        if a.shape!=(len(ty),len(tx)):raise ValueError("Materialized grid geometry mismatch")
        a[outside,:]=np.nan
        units=ds[s.variable].attrs.get("units","")
        normalized=convert(k,a,units)
        raw[k]=a
        metas[k]={"kind":kind,"source":"Copernicus Marine Service" if kind=="model" else "Synthetic ocean regression fixture",
                  "product":PRODUCT_ID,"dataset_id":DATASETS[group][0],"source_url":SOURCE if kind=="model" else None,
                  "run_time":run,"valid_time":valid,"provider_day":requested_day,"time_semantics":"daily_mean",
                  "retrieved_at":utc_now(),"native_shape":list(nshape),"native_spacing_deg":list(spacing),
                  "native_axis_sha256":axis_hash,"native_variable":s.variable,"native_units":units,
                  "grid_resolution_deg":float(resolution),"units":s.unit,"depth_target_m":s.depth_target,
                  "actual_depth_m":depth,"resampling":"nearest native cell; periodic longitude; no fill across masks",
                  "interpretation":interpretation(k)}
        if kind=="model":metas[k]["attribution"]="Contains modified Copernicus Marine Service information. "+PRODUCT_ID+"; nearest-cell sampling and unit conversion."
        out[k]=normalized.astype(np.float32)
    if file_digest:
        digest=file_digest;scope="local input NetCDF file bytes"
    elif stage is not None:
        # Audit file contains native units and selected original coordinate indices, not a full provider file.
        p=Path(stage);p.parent.mkdir(parents=True,exist_ok=True)
        with p.open("wb") as f:
            np.savez_compressed(f,**raw,display_longitude=tx,display_latitude=ty,
                selected_native_lon=np.asarray(ds.longitude.values)[ix],selected_native_lat=np.asarray(ds.latitude.values)[iy],
                native_coverage_mask=~outside,metadata=np.array(json.dumps(metas,sort_keys=True,allow_nan=False)))
        digest=sha256(p);scope="materialized selected native cells NPZ (not full provider file)"
    else:raise ValueError("Require input file hash or sampled audit artifact")
    fields={}
    for k,a in out.items():
        meta={**metas[k],"raw_sha256":digest,"source_digest_scope":scope}
        fields[k]=Snapshot(k,tx,ty,a,meta).validate()
    return fields

def read_netcdf(path,group,requested_day,resolution=1,kind="model"):
    import xarray as xr
    p=Path(path)
    if p.stat().st_size>4*1024**3:raise ValueError("Local NetCDF exceeds 4 GiB import budget; subset first")
    digest=sha256(p)
    with xr.open_dataset(p,decode_times=True,mask_and_scale=True) as ds:
        result=group_fields(ds,group,requested_day,resolution,kind,file_digest=digest)
    for s in result.values():s.meta["raw_filename"]=p.name
    return result

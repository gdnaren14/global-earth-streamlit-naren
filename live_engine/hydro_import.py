"""Validated single-slice CF lat/lon imports. Native products must match explicit contract."""
import hashlib
from pathlib import Path
import numpy as np
from . import hydro_catalog as H
from ._core.grid import Snapshot,target_axes,sha256,utc_now
from .marine_decode import sorted_regular,datetime_value
from ._core.store import publish,manifest
from .data_validator import validate_store

def spatial_sample(da,yn,xn,resolution):
    for n,axis in ((yn,"latitude"),(xn,"longitude")):
        if n not in da.coords or da[n].dims!=(n,):raise ValueError("Expected dimension geographic coordinates")
        u=str(da[n].attrs.get("units","")).lower().replace(" ","_")
        if u not in (("degrees_north","degree_north","degrees_n","degree_n") if axis=="latitude" else ("degrees_east","degree_east","degrees_e","degree_e")):raise ValueError("Expected geographic latitude/longitude degree units; pre-regrid projected grids")
    x=np.asarray(da[xn],float);y=np.asarray(da[yn],float)
    if max(len(x),len(y))>40000 or not np.isfinite(x).all() or not np.isfinite(y).all() or np.any(abs(y)>90.00001):raise ValueError("Invalid coordinate axis")
    x,ix,dx=sorted_regular(x,True);y,iy,dy=sorted_regular(y)
    tx,ty=target_axes(resolution)
    i=ix[np.floor(((tx-x[0])%360)/dx+.5).astype(int)%len(x)]
    j=iy[np.clip(np.floor((ty-y[0])/dy+.5).astype(int),0,len(y)-1)]
    outside=(ty<y[0]-dy/2-1e-6)|(ty>y[-1]+dy/2+1e-6)
    ii,imap=np.unique(i,return_inverse=True);jj,jmap=np.unique(j,return_inverse=True)
    a=np.asarray(da.isel({yn:jj,xn:ii}).transpose(yn,xn).values,float)[np.ix_(jmap,imap)].copy();a[outside,:]=np.nan
    return tx,ty,a,[len(y),len(x)],[dy,dx]

def read_netcdf(path,source,fields,start,end,reference="end",kind=None,resolution=1,
                product_id=None,processing=None,soil_depth=None,baseline=None,quality_mask_note=None,
                source_url=None):
    import xarray as xr
    p=Path(path)
    if p.stat().st_size>4*1024**3:raise ValueError("NetCDF exceeds 4 GiB; subset first")
    digest=sha256(p)
    if source not in H.DIRECT|H.HARMONIZED:raise ValueError("Use supported NetCDF source")
    name,url,native_kind,mapping=H.SOURCES[source];kind=kind or native_kind
    if kind!=native_kind and kind!="synthetic":raise ValueError("Provider data class mismatch")
    if not fields or len(fields)!=len(set(fields)) or not set(fields)<=set(mapping):raise ValueError("Unsupported or repeated field for provider")
    if source in H.HARMONIZED and (not product_id or not processing or not source_url or not source_url.startswith("https://")):raise ValueError("Harmonized file requires exact product ID, HTTPS provenance URL and preprocessing/quality description")
    a,b=H.t(start),H.t(end)
    if b<a or reference not in ("start","end","center"):raise ValueError("Invalid period")
    expected={"start":a,"end":b,"center":a+(b-a)/2}[reference];out={}
    with xr.open_dataset(p,decode_times=True,mask_and_scale=True) as ds:
        fixture=bool(ds.attrs.get("synthetic_fixture")) or "fixtures" in p.resolve().parts
        # A copied fixture retains the explicit synthetic input attribute.
        if fixture and kind!="synthetic":raise ValueError("Synthetic fixture cannot enter provider store")
        for field in fields:
            choices=[v for v in mapping[field] if v in ds.data_vars]
            if len(choices)!=1:raise ValueError("Expected exactly one registered variable for "+field)
            var=choices[0];da=ds[var];unit=da.attrs.get("units","")
            time_names=[n for n in ("valid_time","time") if n in da.coords]
            if len(time_names)!=1:raise ValueError("Expected one decoded CF time coordinate")
            tn=time_names[0];stamp=datetime_value(da[tn])
            if H.t(stamp)!=expected:raise ValueError("Input CF timestamp differs from requested period reference")
            if tn in da.dims:da=da.isel({tn:0},drop=True)
            if { "latitude","longitude"}==set(da.dims):yn,xn="latitude","longitude"
            elif {"lat","lon"}==set(da.dims):yn,xn="lat","lon"
            else:raise ValueError("Select exactly one quality-controlled slice and depth; expected 2D rectilinear lat/lon")
            tx,ty,values,native_shape,spacing=spatial_sample(da,yn,xn,resolution)
            h=(b-a).total_seconds()/3600
            f=H.FIELDS[field];sem=f.semantics
            # ERA5-Land land/soil/snow states at the same end timestamp are instantaneous, not daily totals.
            fa,fb=a,b;fr=reference
            if source=="era5_land" and f.semantics=="instant_or_mean":fa=fb=expected;fr="end";sem="instant"
            elif sem=="instant_or_mean":sem="instant" if a==b else "interval_mean"
            values=H.convert(field,values,unit,source,h)
            md={"kind":kind,"source":name if kind!="synthetic" else "Synthetic hydrology regression fixture","product":name,"provider_product_id":product_id or source,"hydro_source_id":source if kind!="synthetic" else "synthetic","source_url":source_url or url,"valid_time":H.z(fb),"run_time":None,"retrieved_at":utc_now(),"period_start":H.z(fa),"period_end":H.z(fb),"source_time":stamp,"time_reference":fr,"time_semantics":sem,"raw_sha256":digest,"source_digest_scope":"local NetCDF bytes (not independently authenticated)","raw_filename":p.name,"native_variable":var,"native_units":unit,"native_shape":native_shape,"native_spacing_deg":spacing,"grid_resolution_deg":float(resolution),"units":f.unit,"resampling":"nearest native cell; periodic longitude; retain masks and native latitude coverage","provenance_note":processing or "User-supplied provider file; authenticity not independently verified"}
            if field=="hydro_soil_moisture":md["soil_depth"]="0–7 cm ERA5-Land layer 1" if source=="era5_land" else soil_depth
            if field=="hydro_groundwater_anomaly":md["anomaly_baseline"]=baseline
            if field=="hydro_flood_fraction":md["quality_mask_note"]=quality_mask_note
            # Even synthetic input must obey actual provider time/unit contract.
            if kind=="synthetic":
                check={**md,"kind":native_kind,"hydro_source_id":source};H.validate_meta(field,check)
            out[field]=Snapshot(field,tx,ty,values.astype(np.float32),md).validate()
    return out

def publish_hydro(root,fields,allow_synthetic=False):
    if not fields or not set(fields)<=set(H.HYDRO_FIELDS):raise ValueError("Hydrology-only store required")
    kinds={s.meta["kind"] for s in fields.values()}
    if len(kinds)!=1 or ("synthetic" in kinds and not allow_synthetic):raise ValueError("Cannot publish synthetic or mixed modes as provider data")
    old=manifest(root)
    if set(old["layers"])-set(H.HYDRO_FIELDS):raise ValueError("Use a dedicated hydrology store")
    if old["layers"] and old["kind"] not in kinds:raise ValueError("Separate model, observation and synthetic stores")
    # Same layer cannot silently replace a newer period. Use another store for archives.
    for k,s in fields.items():
        s.validate()
        if k in old["layers"] and H.t(s.meta["period_end"])<H.t(old["layers"][k]["meta"]["period_end"]):raise ValueError("Older period rejected; use a historical store")
    return publish(root,fields)

"""Normalized authorized imports; no raw SAR radiometric processing or provider class guessing."""
import numpy as np
import pandas as pd
from .terrain import grid,number

def pair(d,before,after):
    x,y=grid(d,before),grid(d,after)
    if not np.array_equal(x.lat,y.lat) or not np.array_equal(x.lon,y.lon):raise ValueError("Grids differ")
    return x,y

def class_change(d,sar=False,threshold=-17,drop=3):
    """Water classes: 0 dry, 1 water, blank unknown. SAR requires preprocessed dB and quality mask."""
    if sar:
        x,y=pair(d,"before_db","after_db")
        q=grid(d,"valid_mask").z
        if not np.isin(q[np.isfinite(q)],[0,1]).all():raise ValueError("Quality mask must be 0/1/blank")
        if not np.isfinite([threshold,drop]).all() or not -50<=threshold<=0 or not 0<=drop<=30:raise ValueError("Invalid SAR thresholds")
        valid=(q==1)&np.isfinite(x.z)&np.isfinite(y.z)
        if np.any(np.abs(x.z[valid])>80) or np.any(np.abs(y.z[valid])>80):raise ValueError("Expected calibrated backscatter in dB")
        a=x.z<=threshold;b=y.z<=threshold
        candidate=valid&~a&b&((x.z-y.z)>=drop)
    else:
        x,y=pair(d,"before_water","after_water")
        for g in (x,y):
            if not np.isin(g.z[np.isfinite(g.z)],[0,1]).all():raise ValueError("Normalize classes to 0 dry, 1 water, blank unknown")
        valid=np.isfinite(x.z)&np.isfinite(y.z);a=x.z==1;b=y.z==1;candidate=valid&~a&b
    if not valid.any():raise ValueError("No overlapping valid cells")
    result=np.full(x.z.shape,np.nan)
    result[valid]=0;result[valid&a&b]=1;result[valid&a&~b]=2;result[candidate]=3
    # For SAR, water threshold crossings not meeting the drop criterion remain uncertain.
    if sar:result[valid&~a&b&~candidate]=4
    areas={"paired_valid_km2":float(x.area[valid].sum()),"excluded_km2":float(x.area[~valid].sum()),"before_water_km2":float(x.area[valid&a].sum()),"after_water_km2":float(x.area[valid&b].sum()),"candidate_new_water_km2":float(x.area[candidate].sum()),"lost_water_km2":float(x.area[valid&a&~b].sum())}
    return x,result,areas

def swot(d,accepted):
    for k in ("feature_id","granule_id","source","vertical_reference"):
        if d[k].isna().any() or (d[k].astype(str).str.strip()=="").any():raise ValueError("Missing "+k)
    if d.duplicated(["feature_id","time_utc","granule_id"]).any():raise ValueError("Duplicate observation")
    lat,lon=number(d,"latitude"),number(d,"longitude")
    e=number(d,"wse_m",True);q=number(d,"quality_flag")
    if np.any(abs(lat)>90) or np.any(abs(lon)>180) or (q<0).any() or (q!=np.floor(q)).any():raise ValueError("Invalid coordinates or integer flags")
    out=d.copy();out["time_utc"]=pd.to_datetime(d["time_utc"],utc=True,format="ISO8601")
    if len(accepted)==0:raise ValueError("Explicit product-specific quality flag mapping required")
    for k in ("area_km2","discharge_m3s"):
        if k in out:
            vals=number(out,k,True)
            if (vals[np.isfinite(vals)]<0).any():raise ValueError("Negative "+k+"; normalize fill values to blanks")
    out["accepted"]=np.isin(q,accepted)&np.isfinite(e)
    return out.sort_values("time_utc")

def history(d):
    for k in ("event","source","method","region"):
        if d[k].isna().any() or (d[k].astype(str).str.strip()=="").any():raise ValueError("Missing "+k)
    d=d.copy();d["date_utc"]=pd.to_datetime(d["date_utc"],utc=True,format="ISO8601")
    a=number(d,"mapped_water_km2",True);c=number(d,"valid_coverage_km2",True)
    if (a[np.isfinite(a)]<0).any() or (c[np.isfinite(c)]<=0).any() or np.any((a>c)&np.isfinite(a)&np.isfinite(c)) or np.any(np.isfinite(a)&~np.isfinite(c)):raise ValueError("Mapped area requires positive valid coverage and must not exceed it")
    if d.duplicated(["event","date_utc","region","method","source"]).any():raise ValueError("Duplicate archive entry")
    return d.sort_values("date_utc")

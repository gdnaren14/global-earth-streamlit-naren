"""Derived hydrology: only true contiguous precipitation totals, or month-specific z score."""
import hashlib,json
import numpy as np
from . import hydro_catalog as H
from ._core.grid import Snapshot,utc_now

def same_precip(snapshots):
    if not snapshots:raise ValueError("Empty input")
    a=snapshots[0]
    for s in snapshots:
        s.validate()
        if s.field!="hydro_total_precip" or s.meta["time_semantics"]!="interval_total":raise ValueError("Only actual accumulated precipitation accepted, not instantaneous rates")
        if not np.array_equal(s.lon,a.lon) or not np.array_equal(s.lat,a.lat):raise ValueError("Grid mismatch")
        for k in ("kind","source","product","provider_product_id","hydro_source_id","units"):
            if s.meta.get(k)!=a.meta.get(k):raise ValueError("Mixed source or data class")
    return a

def digest(items):
    return hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest()
def refs(snapshots):
    return [{"sha256":s.meta["raw_sha256"],"scope":s.meta["source_digest_scope"],"start":s.meta["period_start"],"end":s.meta["period_end"]} for s in snapshots]
def accumulate(snapshots):
    if not 2<=len(snapshots)<=366:raise ValueError("Need 2–366 actual accumulation intervals")
    a=same_precip(snapshots);parts=sorted(snapshots,key=lambda s:H.t(s.meta["period_start"]))
    for p,n in zip(parts,parts[1:]):
        if H.t(p.meta["period_end"])!=H.t(n.meta["period_start"]):raise ValueError("Overlapping or missing precipitation interval")
    valid=np.ones(a.values.shape,bool);total=np.zeros(a.values.shape,np.float64)
    for s in parts:
        mask=np.isfinite(s.values);valid &=mask;total+=np.where(mask,s.values,0)
    total[~valid]=np.nan
    start,end=parts[0].meta["period_start"],parts[-1].meta["period_end"];components=refs(parts)
    meta={**a.meta,"hydro_source_id":"synthetic" if a.meta["kind"]=="synthetic" else "derived_accum","source":a.meta["source"],"period_start":start,"period_end":end,"source_time":end,"time_reference":"end","valid_time":end,"run_time":None,"raw_sha256":digest(components),"source_digest_scope":"SHA-256 of input source hashes and time intervals (not raw file)","components":components,"retrieved_at":utc_now(),"provenance_note":"Sum of contiguous true precipitation accumulations; missing cell in any component remains missing"}
    return Snapshot(a.field,a.lon,a.lat,total.astype(np.float32),meta).validate()

def drought_z(target,baseline):
    if not 30<=len(baseline)<=100:raise ValueError("Need 30–100 baseline years for same calendar month")
    a=same_precip([target,*baseline]);start=H.t(target.meta["period_start"]);end=H.t(target.meta["period_end"])
    if not H.is_month(start,end):raise ValueError("Target must be complete calendar month")
    years=[]
    for s in baseline:
        x,y=H.t(s.meta["period_start"]),H.t(s.meta["period_end"])
        if not H.is_month(x,y) or x.month!=start.month or x.year>=start.year:raise ValueError("Baseline must be earlier same-calendar-month totals")
        years.append(x.year)
    if years!=sorted(set(years)) or any(b!=a+1 for a,b in zip(years,years[1:])):raise ValueError("Use contiguous unique chronological baseline years")
    mask=np.isfinite(target.values);mean=np.zeros(a.values.shape,np.float64);m2=np.zeros_like(mean)
    for n,s in enumerate(baseline,1):
        valid=np.isfinite(s.values);mask &=valid;v=np.where(valid,s.values,0).astype(np.float64)
        delta=v-mean;mean+=delta/n;m2+=delta*(v-mean)
    sd=np.sqrt(np.maximum(0,m2/(len(baseline)-1)))
    z=np.full(target.values.shape,np.nan);np.divide(target.values-mean,sd,out=z,where=mask&(sd>0))
    components=refs([target,*baseline])
    m={**target.meta,"hydro_source_id":"synthetic" if a.meta["kind"]=="synthetic" else "derived_z","units":"1","time_semantics":"monthly_anomaly","source_time":end.isoformat().replace("+00:00","Z"),"time_reference":"end","run_time":None,"baseline_years":years,"components":components,"raw_sha256":digest(components),"source_digest_scope":"SHA-256 of input source hashes and periods (not raw file)","native_units":"mm","retrieved_at":utc_now(),"provenance_note":"Same-calendar-month precipitation z score, sample standard deviation; all baseline years required per cell; not SPI"}
    return Snapshot("hydro_drought_z",target.lon,target.lat,z.astype(np.float32),m).validate()

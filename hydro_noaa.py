"""NOAA provider subset conversion; exact six-hour accumulations, never rate extrapolation."""
from datetime import timedelta
from pathlib import Path
import numpy as np
from . import hydro_catalog as H
from ._core import noaa,decode
from ._core.grid import Snapshot,sha256,utc_now,resample
from ._core.store import read_field

def from_noaa_rate(root):
    s=read_field(root,"rainfall")
    if s.meta["kind"]!="model" or s.meta.get("source")!="NOAA NCEP GFS" or s.meta.get("native_variable")!="prate":raise ValueError("Expected genuine archived GFS precipitation rate metadata")
    t=s.meta["valid_time"]
    m={**s.meta,"hydro_source_id":"noaa_gfs","provider_product_id":"NOAA GFS 0.25-degree PRATE","period_start":t,"period_end":t,"source_time":t,"time_reference":"end","time_semantics":"instant","source_digest_scope":"original archived GRIB subset bytes","provenance_note":"Copied verified archived instantaneous GFS rainfall rate; no time accumulation inferred"}
    return Snapshot("hydro_precip_rate",s.lon,s.lat,s.values,m).validate()

def select_apcp(lead):
    def selector(entries,text):
        rows=[s for s in text.splitlines() if s.strip()]
        if len(rows)!=len(entries):raise ValueError("Inventory mismatch")
        sel=[e for e,r in zip(entries,rows) if ":APCP:surface:"+str(lead-6)+"-"+str(lead)+" hour acc fcst:" in r]
        if len(sel)!=1:raise ValueError("Expected exact six-hour APCP accumulation")
        return sel
    return selector

def decode_apcp(path,cycle,lead,resolution=1):
    import eccodes as ec
    if isinstance(lead,bool) or lead<6 or lead>120 or lead%6:raise ValueError("Use a 6-hour forecast endpoint 6..120")
    p=Path(path)
    if p.stat().st_size>50*1024*1024:raise ValueError("Selected GRIB exceeds budget")
    run=noaa.cycle_parse(cycle);end=run+timedelta(hours=lead);start=end-timedelta(hours=6)
    with p.open("rb") as f:
        g=ec.codes_grib_new_from_file(f)
        if g is None:raise ValueError("No GRIB message")
        try:
            def get(k):return ec.codes_get(g,k)
            if get("centre")!="kwbc" or get("gridType")!="regular_ll" or get("typeOfLevel")!="surface" or get("stepType")!="accum" or get("discipline")!=0 or get("parameterCategory")!=1 or get("parameterNumber")!=8:raise ValueError("Not a NOAA total precipitation accumulation")
            if get("stepUnits") not in (1,"h") or get("startStep")!=lead-6 or get("endStep")!=lead:raise ValueError("Unexpected accumulation interval")
            if H.t(decode.grib_date(get("dataDate"),get("dataTime")))!=run or H.t(decode.grib_date(get("validityDate"),get("validityTime")))!=end:raise ValueError("Unexpected GRIB timestamp")
            v=np.asarray(ec.codes_get_array(g,"values"),float)
            if get("bitmapPresent"):v[~np.asarray(ec.codes_get_array(g,"bitmap"),bool)]=np.nan
            x,y,a=decode.matrix(ec.codes_get_array(g,"longitudes"),ec.codes_get_array(g,"latitudes"),v)
            unit=get("units");tx,ty,val=resample(x,y,H.convert("hydro_total_precip",a,unit,"noaa_gfs",6),resolution)
        finally:ec.codes_release(g)
        extra=ec.codes_grib_new_from_file(f)
        if extra is not None:ec.codes_release(extra);raise ValueError("Expected one selected APCP GRIB message")
    m={"kind":"model","source":"NOAA NCEP GFS","product":"GFS 0.25-degree six-hour total precipitation","provider_product_id":"NOAA GFS APCP","hydro_source_id":"noaa_gfs","source_url":noaa.object_url(cycle,lead,"atmos"),"run_time":H.z(run),"valid_time":H.z(end),"period_start":H.z(start),"period_end":H.z(end),"source_time":H.z(end),"time_reference":"end","time_semantics":"interval_total","units":"mm","native_units":unit,"native_variable":"APCP","grid_resolution_deg":float(resolution),"retrieved_at":utc_now(),"raw_sha256":sha256(p),"raw_filename":p.name,"source_digest_scope":"selected GRIB byte ranges","resampling":"nearest native cell; periodic longitude; retain mask","provenance_note":"Direct six-hour accumulation, not rate extrapolation"}
    return Snapshot("hydro_total_precip",tx,ty,val,m).validate()
def acquire(cycle,lead,dest,resolution=1):
    if isinstance(lead,bool) or lead<6 or lead>120 or lead%6:raise ValueError("6-hour endpoints only")
    noaa.download(cycle,lead,"atmos",dest,selector=select_apcp(lead))
    return decode_apcp(dest,cycle,lead,resolution)

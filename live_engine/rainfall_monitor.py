"""NOAA rain-rate, forecast and direct precipitation accumulation acquisition."""
from datetime import timedelta
from pathlib import Path
import tempfile
import numpy as np
from ._core import noaa,decode
from ._core.grid import iso
from ._core.store import manifest,read_field,publish,atomic_bytes
from ._core.remote import read_manifest,read_remote_field
from ._core.render import kmz_bytes,network_link
from .timeline_archive import write_series,load_series
from .timeline_exporter import kmz
from .hydro_noaa import acquire as acquire_apcp

ROOT=Path(__file__).resolve().parents[1]
HIST=ROOT/"data/rainfall/historical_noaa"
LATEST=ROOT/"data/latest"
FORECAST=ROOT/"data/timeline/rainfall_latest"
ACCUM=ROOT/"data/rainfall/latest_accum"
IMERG=ROOT/"data/rainfall/imerg"

def validate_noaa(s,key):
    s.validate()
    if s.field!=key or s.meta.get("kind")!="model" or s.meta.get("source")!="NOAA NCEP GFS":raise ValueError("Expected NOAA GFS model data")
    if key=="rainfall" and s.meta.get("native_variable")!="prate":raise ValueError("Expected instantaneous PRATE")
    if key=="hydro_total_precip" and (s.meta.get("native_variable","").upper()!="APCP" or s.meta.get("time_semantics")!="interval_total"):raise ValueError("Expected direct APCP interval")
    return s

def load_noaa(root,key="rainfall",remote=False):
    if key not in ("rainfall","hydro_total_precip"):raise ValueError("Unknown rain quantity")
    s=read_remote_field(root,key,read_manifest(root)) if remote else read_field(root,key,manifest(root))
    return validate_noaa(s,key)

def fetch_rate(cycle,work,lead,resolution=1):
    run=noaa.cycle_parse(cycle)
    raw=Path(work)/f"{cycle}_{lead:03d}_extras.grib2"
    info=noaa.download(cycle,lead,"extras",raw)
    # Check the actual GRIB statistical processing type, not just the inventory name.
    import eccodes as ec
    count=0
    with raw.open("rb") as f:
        while (g:=ec.codes_grib_new_from_file(f)) is not None:
            try:
                if ec.codes_get(g,"shortName")=="prate":
                    count+=1
                    if ec.codes_get(g,"stepType")!="instant" or ec.codes_get(g,"centre")!="kwbc" or ec.codes_get(g,"typeOfLevel")!="surface":
                        raise ValueError("Expected NCEP instantaneous surface precipitation rate")
            finally:ec.codes_release(g)
    if count!=1:raise ValueError("Expected exactly one PRATE GRIB message")
    fields=decode.decode_grib(raw,"extras",resolution,info["url"],iso(run),iso(run+timedelta(hours=lead)))
    return validate_noaa(fields["rainfall"],"rainfall")

def forecast(root=FORECAST,cycle=None,leads=(0,6,12,18,24),resolution=1,fetcher=None):
    if not 1<=len(leads)<=21 or list(leads)!=sorted(set(leads)) or any(type(h)!=int or h<0 or h>120 or h%6 for h in leads):
        raise ValueError("Choose 1–21 ascending distinct 6-hour leads in 0–120")
    if not 1<=resolution<=5:raise ValueError("Resolution must be 1–5 degrees")
    fetcher=fetcher or fetch_rate
    errors=[]
    for c in [cycle] if cycle else noaa.latest_candidates(count=3):
        try:
            run=noaa.cycle_parse(c)
            with tempfile.TemporaryDirectory() as temp:
                frames=[]
                for h in leads:
                    s=validate_noaa(fetcher(c,temp,h,resolution),"rainfall")
                    if iso(s.meta["run_time"])!=iso(run) or iso(s.meta["valid_time"])!=iso(run+timedelta(hours=h)):raise ValueError("Unexpected model cycle or lead")
                    frames.append({"rainfall":s})
            return write_series(root,frames,"forecast",6)
        except Exception as e:errors.append(f"{c}: {e}")
    raise RuntimeError("No complete forecast cycle: "+"; ".join(errors))

def accumulation(root,cycle,lead=6,resolution=1,fetcher=None):
    fetcher=fetcher or acquire_apcp
    run=noaa.cycle_parse(cycle)
    if type(lead)!=int or lead<6 or lead>120 or lead%6:raise ValueError("Use 6-hour endpoints 6..120")
    with tempfile.TemporaryDirectory() as temp:
        s=validate_noaa(fetcher(cycle,lead,Path(temp)/"apcp.grib2",resolution),"hydro_total_precip")
    end=run+timedelta(hours=lead)
    if iso(s.meta["run_time"])!=iso(run) or iso(s.meta["period_start"])!=iso(end-timedelta(hours=6)) or iso(s.meta["period_end"])!=iso(end):
        raise ValueError("Period does not match requested accumulation")
    old=manifest(root)["layers"].get(s.field)
    if old and iso(old["meta"]["valid_time"])>iso(s.meta["valid_time"]):raise ValueError("Older accumulation cannot replace latest")
    publish(root,{s.field:s})
    return s

def export(root,output):
    idx,frames=load_series(root)
    if idx["kind"]!="model" or idx["mode"]!="forecast":raise ValueError("NOAA forecast only")
    for fs in frames:validate_noaa(fs["rainfall"],"rainfall")
    return atomic_bytes(output,kmz(idx,frames,"rainfall"))

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("fetch-forecast");a.add_argument("--cycle");a.add_argument("--root",default=str(FORECAST));a.add_argument("--leads",default="0,6,12,18,24");a.add_argument("--resolution",type=float,default=1)
    a=sub.add_parser("fetch-accumulation");a.add_argument("--cycle");a.add_argument("--forecast-root",default=str(FORECAST));a.add_argument("--lead",type=int,default=6);a.add_argument("--root",default=str(ACCUM))
    a=sub.add_parser("export-forecast");a.add_argument("--root",default=str(FORECAST));a.add_argument("--output",required=True)
    a=sub.add_parser("export-snapshot");a.add_argument("--root",default=str(HIST));a.add_argument("--key",choices=["rainfall","hydro_total_precip"],default="rainfall");a.add_argument("--output",required=True)
    a=sub.add_parser("network-link");a.add_argument("--url",required=True);a.add_argument("--output",required=True)
    x=p.parse_args()
    if x.cmd=="fetch-forecast":
        idx=forecast(x.root,x.cycle,[int(v) for v in x.leads.split(",")],x.resolution)
        print([r["valid"] for r in idx["frames"]])
    elif x.cmd=="fetch-accumulation":
        from .timeline_archive import read_index
        from .timeline_archive import dt
        c=x.cycle or dt(read_index(x.forecast_root)["frames"][0]["run"]).strftime("%Y%m%d%H")
        print(accumulation(x.root,c,x.lead).meta)
    elif x.cmd=="export-forecast":print(export(x.root,x.output))
    elif x.cmd=="export-snapshot":print(atomic_bytes(x.output,kmz_bytes(load_noaa(x.root,x.key))))
    else:print(atomic_bytes(x.output,network_link(x.url)))
if __name__=="__main__":main()

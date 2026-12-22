"""Reported historical depths, raw-waveform descriptors and GNSS demonstration."""
import csv,io,math
from pathlib import Path
import numpy as np
from live_engine.seismic_v10j.evidence import utc,iso
from live_engine.seismic_v10k.catalogue import archive,read_latest
from live_engine.seismic_v10k.waveforms import parse_mseed
from .terrain import ROOT,FIXTURES

def events():
    meta,rows=archive()
    return meta,rows

def depth_rows(rows,west=72,east=81,south=8,north=19):
    if not (-180<=west<east<=180 and -90<=south<north<=90):raise ValueError("Invalid region")
    out=[]
    for r in rows:
        if west<=r["lon"]<=east and south<=r["lat"]<=north:
            depth=r["depth_km"]
            if not isinstance(depth,(float,int)) or not math.isfinite(depth):continue
            out.append({**r,"depth_note":"Reported catalogue depth; accuracy and method not supplied here"})
    return out

def historic_waveform():
    p=ROOT/"data/seismic_v10d/snapshots/anmo_historical.mseed"
    return parse_mseed(p.read_bytes())[0]
def descriptors(values):
    a=np.asarray(values,dtype=float)
    if a.ndim!=1 or not 1<=len(a)<=250000 or not np.isfinite(a).all():raise ValueError("Invalid raw waveform")
    # Scale before squaring to avoid overflow; clip extremes not permitted.
    if np.max(np.abs(a))>1e20:raise ValueError("Raw sample magnitude out of range")
    centered=a-a.mean()
    return {"samples":len(a),"mean_raw":float(a.mean()),"centered_rms_raw":float(np.sqrt(np.mean(centered**2))),
            "peak_abs_centered_raw":float(np.max(np.abs(centered))),"peak_to_peak_raw":float(np.ptp(a))}
GNSS_HEADER=["time_utc","east_mm","north_mm","up_mm"]
def parse_gnss(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=1_000_000:raise ValueError("CSV size invalid")
    rows=[]
    try:
        r=csv.reader(io.StringIO(raw.decode("utf-8-sig")),strict=True)
        if next(r)!=GNSS_HEADER:raise ValueError("Require exact CSV header: "+",".join(GNSS_HEADER))
        for i,line in enumerate(r):
            if i>=10000 or len(line)!=4:raise ValueError("CSV row cap or shape invalid")
            t=utc(line[0]);v=[float(x) for x in line[1:]]
            if not all(math.isfinite(x) and abs(x)<=1e7 for x in v):raise ValueError("Invalid GNSS displacement")
            rows.append((t,*v))
        if len(rows)<2:raise ValueError("At least two epochs required")
        rows.sort(key=lambda r:r[0])
        if any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):raise ValueError("Duplicate epochs")
        return rows
    except (csv.Error,UnicodeError,StopIteration,OverflowError,TypeError) as e:raise ValueError("Invalid GNSS CSV") from e

def relative_gnss(rows):
    data=np.array([r[1:] for r in rows],dtype=float)
    delta=data-data[0]
    return [{"time_utc":iso(row[0]),"east_delta_mm":float(d[0]),"north_delta_mm":float(d[1]),
             "up_delta_mm":float(d[2]),"horizontal_delta_mm":float(np.hypot(d[0],d[1]))} for row,d in zip(rows,delta)]

def load_demo():
    return parse_gnss((FIXTURES/"synthetic_gnss_enu.csv").read_bytes())

def conceptual_layers(thickness):
    if not isinstance(thickness,(int,float)) or not math.isfinite(thickness) or not 20<=thickness<=60:
        raise ValueError("Choose illustrative crust thickness 20–60 km")
    return [("Illustrative upper crust",0,thickness*.5),("Illustrative lower crust",thickness*.5,thickness),
            ("Illustrative upper mantle",thickness,80)]

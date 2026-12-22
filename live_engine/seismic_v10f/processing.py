"""Bounded data adapters and synchronization for research, not an event detector."""
import csv,io
import numpy as np
from datetime import datetime,timezone
from pathlib import Path
from .schema import MAX_BODY,MAX_SAMPLES,packet,station
from live_engine.seismic_v10e.stream import load_snapshot
def from_snapshot(path):
    d=load_snapshot(path)
    if d["kind"]=="seedlink_capture" and d["status"] not in ("receiving","completed","closed"):
        raise ValueError("Failed/unavailable capture: no waveform published")
    if len(d["x"])<2:raise ValueError("No valid paired waveform")
    return {"stream_id":d["sid"],"source_kind":d["kind"],"units":"counts","rate_hz":d["rate"],"t":d["t"],"x":d["x"]}
def accelerometer_csv(raw,stream,axis,rate,synthetic=False):
    if len(raw)>MAX_BODY or axis not in ("east","north","up"):raise ValueError("Invalid file or axis")
    col=axis+"_m_s2";reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not reader.fieldnames or not {"time_utc",col}<=set(reader.fieldnames):raise ValueError("CSV requires time_utc and chosen SI acceleration axis")
    t=[];x=[]
    for row in reader:
        if len(t)>=MAX_SAMPLES:raise ValueError("Too many samples")
        dt=datetime.fromisoformat(row["time_utc"].replace("Z","+00:00"))
        if dt.tzinfo is None:raise ValueError("UTC/timezone offset required")
        t.append(dt.timestamp());x.append(float(row[col]))
    v={"stream_id":stream,"source_kind":"synthetic_acceleration" if synthetic else "user_calibrated_acceleration","units":"m/s²","rate_hz":rate,"t":t,"x":x}
    # Same validation as gateway; uploader metadata is not instrument certification.
    packet(v,{"stream_id":stream,"source_kind":v["source_kind"]})
    return v
def synchronize(a,b,tolerance_samples=.002):
    # Equal rate, units and source classes; compare only common timestamps. No resampling.
    if a["units"]!=b["units"] or a["source_kind"]!=b["source_kind"] or not np.isclose(a["rate_hz"],b["rate_hz"],rtol=1e-9,atol=0):raise ValueError("Equal units, source kind and sample rate required")
    rate=a["rate_hz"];ta=np.asarray(a["t"]);tb=np.asarray(b["t"])
    if len(ta)<2 or len(tb)<2:raise ValueError("Need two waveforms")
    base=min(ta[0],tb[0]);ia=(ta-base)*rate;ib=(tb-base)*rate
    tol=max(tolerance_samples,np.spacing(max(abs(ta[-1]),abs(tb[-1])))*rate*4)
    if np.any(abs(ia-np.rint(ia))>tol) or np.any(abs(ib-np.rint(ib))>tol):raise ValueError("Different sample-grid alignment")
    _,i,j=np.intersect1d(np.rint(ia).astype(np.int64),np.rint(ib).astype(np.int64),return_indices=True)
    if len(i)<2:raise ValueError("Fewer than two common samples; no interpolation")
    x,y=np.asarray(a["x"])[i],np.asarray(b["x"])[j]
    r=None if len(i)<3 or np.ptp(x)==0 or np.ptp(y)==0 else float(np.corrcoef(x,y)[0,1])
    return {"t":ta[i],"a":x,"b":y,"samples":len(i),"pearson_r":r,"units":a["units"]}

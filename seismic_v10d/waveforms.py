"""Raw digital counts; no physical units or magnitude inferred without calibration."""
from io import BytesIO
import csv
import numpy as np
from scipy.signal import welch
from .sources import utc,MAX_BYTES

def trace(sid,times,values,rate,kind="raw counts"):
    t=np.asarray(times,dtype=float);x=np.asarray(values,dtype=float);rate=float(rate)
    if not sid or t.ndim!=1 or x.shape!=t.shape or not 2<=len(t)<=500_000:
        raise ValueError("One trace of 2–500000 samples required")
    if not np.isfinite(t).all() or not np.isfinite(x).all() or not np.isfinite(rate) or not 0<rate<=10000:
        raise ValueError("Nonfinite samples or invalid sample rate")
    return dict(sid=sid,t=t,x=x,rate=rate,kind=kind)

def geocsv(raw):
    """Read single GeoCSV dataset, preserving timestamp and raw counts."""
    if not raw or len(raw)>MAX_BYTES:raise ValueError("No data or file too large")
    meta={};records=[];header=None
    for line in raw.decode("utf-8-sig").splitlines():
        line=line.strip()
        if not line:continue
        if line.startswith("#"):
            key,sep,value=line[1:].partition(":")
            if sep:
                key=key.strip().lower()
                if key in ("dataset","sid") and key in meta:raise ValueError("Multiple datasets are not supported")
                meta[key]=value.strip()
            continue
        fields=next(csv.reader([line],skipinitialspace=True))
        if header is None:
            header=[x.strip().lower() for x in fields]
            if header!=["time","sample"]:raise ValueError("Expected Time, Sample columns")
            continue
        if len(fields)!=2 or len(records)>=500000:raise ValueError("Invalid or excessive samples")
        records.append((utc(fields[0]).timestamp(),float(fields[1])))
    if "counts" not in meta.get("field_unit","").lower():raise ValueError("Expected raw digital counts")
    if int(meta.get("sample_count",-1))!=len(records):raise ValueError("GeoCSV sample count mismatch")
    return trace(meta.get("sid"),[r[0] for r in records],[r[1] for r in records],meta["sample_rate_hz"])

def miniseed(raw):
    """Decode via ObsPy when installed, preserve segments; no merge/interpolation."""
    if not raw or len(raw)>MAX_BYTES:raise ValueError("No data or file too large")
    try:from obspy import read
    except ImportError as e:raise RuntimeError("Install obspy in requirements.txt to decode MiniSEED") from e
    st=read(BytesIO(raw),format="MSEED")
    if sum(len(tr.data) for tr in st)>500000:raise ValueError("Too many samples")
    result=[]
    for tr in st:
        if np.ma.isMaskedArray(tr.data):raise ValueError("Masked data not supported")
        t=float(tr.stats.starttime.timestamp)+np.arange(len(tr.data))/tr.stats.sampling_rate
        if len(t)<2:raise ValueError("Segment shorter than two samples")
        result.append(trace(tr.id,t,tr.data,tr.stats.sampling_rate))
    return result

def assemble_segments(segments):
    if not segments:raise ValueError("No segments")
    a=segments[0]
    if any(s["sid"]!=a["sid"] or not np.isclose(s["rate"],a["rate"],rtol=1e-8,atol=0) for s in segments):
        raise ValueError("Select one NSLC and one sample rate")
    # Sort segments, preserve internal ordering and overlapping timestamps.
    order=sorted(segments,key=lambda x:x["t"][0])
    return trace(a["sid"],np.concatenate([s["t"] for s in order]),np.concatenate([s["x"] for s in order]),a["rate"],a["kind"])

def quality(w):
    t,x,rate=w["t"],w["x"],w["rate"]
    delta=np.diff(t)*rate
    # Epoch precision tolerance; flag off-grid cadence rather than rounding arbitrary times.
    tol=max(.002,np.spacing(max(abs(t)))*rate*4)
    nearest=np.rint(delta)
    grid=np.abs(delta-nearest)<=tol
    gaps=(grid)&(nearest>1)
    defects=(~grid)|(nearest<=0)
    return dict(samples=len(x),sample_rate_hz=rate,span_s=float(t[-1]-t[0]),
        missing_between_samples=int(np.sum(nearest[gaps]-1)),gap_intervals=int(gaps.sum()),
        duplicate_or_reverse_intervals=int((delta<=0).sum()),off_grid_intervals=int((~grid).sum()),
        timing_contiguous=bool(not gaps.any() and not defects.any()),
        longest_identical_run=_flat_run(x),rms_counts=float(np.sqrt(np.mean(x*x))),
        mean_counts=float(np.mean(x)),peak_abs_counts=float(np.max(np.abs(x))))

def _flat_run(x):
    cut=np.flatnonzero(np.diff(x)!=0)+1
    return int(np.diff(np.r_[0,cut,len(x)]).max())

def noise_psd(w,segment=256):
    q=quality(w)
    if not q["timing_contiguous"]:raise ValueError("PSD needs contiguous regularly sampled data; select a clean segment")
    if len(w["x"])<16:raise ValueError("PSD requires at least 16 samples")
    return welch(w["x"],fs=w["rate"],window="hann",nperseg=min(int(segment),len(w["x"])),
                 detrend="constant",scaling="density")

def synthetic():
    t=1735689600+np.arange(2048)/40
    x=np.round(600*np.sin(2*np.pi*1.5*(t-t[0]))+70*np.cos(2*np.pi*5*(t-t[0])))
    return trace("SYNTHETIC.KA.00.BHZ",t,x,40,"synthetic digital counts")

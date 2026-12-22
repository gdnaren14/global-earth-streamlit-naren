"""Calibrated single-component time-series analysis. No intensity or Richter inference."""
import csv,io,math,re
import numpy as np
from scipy.signal import detrend,butter,sosfiltfilt
from live_engine.seismic_v10a.core import number,timestamp

G0=9.80665
def series(text,value_column):
    r=csv.DictReader(io.StringIO(text))
    if not {"time_s",value_column}.issubset(r.fieldnames or []):raise ValueError("Required columns: time_s,"+value_column)
    pairs=[]
    for i,row in enumerate(r):
        if i>=200000:raise ValueError("Maximum 200000 samples")
        pairs.append((number(row["time_s"]),number(row[value_column])))
    if len(pairs)<4:raise ValueError("At least four samples required")
    t,x=np.array(pairs,dtype=float).T
    return validate_trace(t,x)

def validate_trace(t,x):
    t,x=np.asarray(t,dtype=float),np.asarray(x,dtype=float)
    if t.ndim!=1 or x.shape!=t.shape or not 4<=len(t)<=200000 or not np.isfinite(t).all() or not np.isfinite(x).all():
        raise ValueError("Finite, equally sized 1-D traces of 4–200000 samples required")
    dt=np.diff(t)
    if np.any(dt<=0) or not np.allclose(dt,np.median(dt),rtol=1e-3,atol=1e-9):
        raise ValueError("Uniform, increasing sample times required; no gap interpolation")
    return t,x

def pga(t,a):
    t,a=validate_trace(t,a)
    peak=float(np.max(np.abs(a)))
    return {"pga_m_s2":peak,"pga_g":peak/G0,"pga_cm_s2":peak*100,"time_s":float(t[np.argmax(np.abs(a))])}

def pgv(t,v):
    t,v=validate_trace(t,v)
    peak=float(np.max(np.abs(v)))
    return {"pgv_m_s":peak,"pgv_cm_s":peak*100,"time_s":float(t[np.argmax(np.abs(v))])}

def derive_velocity(t,a,highpass_hz=.1):
    """Optional experimental derived velocity; baseline and filter dependence disclosed."""
    t,a=validate_trace(t,a)
    fs=1/np.median(np.diff(t))
    if not 0<highpass_hz<fs/2 or len(t)<64:raise ValueError("Require >=64 samples and a cutoff below Nyquist")
    ac=detrend(a,type="linear")
    # Trapezoid integrate; remove drift with zero-phase highpass.
    v=np.r_[0,np.cumsum((ac[1:]+ac[:-1])*np.diff(t)/2)]
    return sosfiltfilt(butter(2,highpass_hz,btype="highpass",fs=fs,output="sos"),v)

def phase_interval(t,p,s):
    t,_=validate_trace(t,np.zeros(len(t)))
    p,s=number(p),number(s)
    if not t[0]<=p<s<=t[-1]:raise ValueError("Require ordered P, S picks within trace")
    return s-p

def demo():
    t=np.arange(0,40,.01)
    pulse=lambda at,f,decay:np.where(t>=at,np.exp(-np.maximum(t-at,0)/decay)*np.sin(2*np.pi*f*(t-at)),0.)
    a=.018*pulse(7,4,2)+.06*pulse(13,2,5)
    return t,a

def gnss(text):
    """Fit east/north/up position offsets from one consistently processed station."""
    r=csv.DictReader(io.StringIO(text))
    cols=["time_utc","east_mm","north_mm","up_mm"]
    if not set(cols)<=set(r.fieldnames or []):raise ValueError("Required: "+",".join(cols))
    ts=[];data=[]
    for i,row in enumerate(r):
        if i>=20000:raise ValueError("Max 20000 observations")
        ts.append(timestamp(row["time_utc"]));data.append([number(row[x]) for x in cols[1:]])
    if len(ts)<3:raise ValueError("At least three observations")
    days=np.array([(t-ts[0]).total_seconds()/86400 for t in ts])
    if np.any(np.diff(days)<=0):raise ValueError("Times must be strictly increasing")
    y=np.array(data);delta=y[-1]-y[0]
    coefs=np.linalg.lstsq(np.c_[days/365.25,np.ones(len(days))],y,rcond=None)[0]
    return {"time_utc":[t.isoformat() for t in ts],"days":days,"positions":y,
            "delta_mm":delta,"trend_mm_year":coefs[0],"span_days":float(days[-1])}

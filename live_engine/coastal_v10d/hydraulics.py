"""Reference arithmetic only, not a dam control or operational hydraulic model."""
import numpy as np
import pandas as pd
from .terrain import number

def storage_curve(d,levels):
    h=number(d,"elevation_m");s=number(d,"storage_m3")
    if len(h)<2 or np.any(np.diff(h)<=0) or np.any(np.diff(s)<0) or np.any(s<0):raise ValueError("Require increasing elevation, nondecreasing nonnegative storage")
    q=np.asarray(levels,float)
    if not np.isfinite(q).all() or np.any(q<h[0]) or np.any(q>h[-1]):raise ValueError("No extrapolation outside surveyed curve")
    return np.interp(q,h,s)

def balance(d,initial):
    """Interval mean flows (m³/s), interval duration (h) and optional net surface volume (m³)."""
    if not np.isfinite(initial) or initial<0:raise ValueError("Initial storage must be nonnegative")
    t=pd.to_datetime(d["interval_start_utc"],utc=True,format="ISO8601")
    dt=number(d,"duration_h");i=number(d,"inflow_m3s");o=number(d,"outflow_m3s")
    if not (dt>0).all() or (dt>744).any() or min(i.min(),o.min())<0:raise ValueError("Positive interval durations <=744 h and nonnegative flows required")
    if len(t)>1 and not ((t.iloc[1:].reset_index(drop=True)-t.iloc[:-1].reset_index(drop=True)-pd.to_timedelta(dt[:-1],unit="h")).abs()<=pd.Timedelta(milliseconds=1)).all():raise ValueError("Intervals must be chronological and contiguous")
    v=number(d,"net_surface_m3") if "net_surface_m3" in d else np.zeros(len(d))
    change=(i-o)*dt*3600+v;s=initial+np.cumsum(change)
    if not np.isfinite(s).all() or (s<0).any():raise ValueError("Inconsistent water balance: negative or invalid calculated storage")
    out=d.copy();out["interval_end_utc"]=t+pd.to_timedelta(dt,unit="h");out["change_m3"]=change;out["calculated_storage_m3"]=s
    if "observed_end_storage_m3" in d:
        obs=number(d,"observed_end_storage_m3",True)
        if (obs[np.isfinite(obs)]<0).any():raise ValueError("Negative observed volume")
        out["observed_minus_calculated_m3"]=obs-s
    return out

def manning(depth,width,side,n,slope):
    h=np.asarray(depth,float)
    if not np.isfinite([width,side,n,slope]).all() or not np.isfinite(h).all() or width<=0 or side<0 or n<=0 or slope<=0 or np.any(h<=0):raise ValueError("Invalid geometry, roughness or bed slope")
    a=h*(width+side*h);perim=width+2*h*np.sqrt(1+side**2);r=a/perim
    v=r**(2/3)*np.sqrt(slope)/n
    return pd.DataFrame(dict(depth_m=np.atleast_1d(h),area_m2=np.atleast_1d(a),hydraulic_radius_m=np.atleast_1d(r),velocity_m_s=np.atleast_1d(v),discharge_m3_s=np.atleast_1d(v*a)))

def rainfall_summary(d,window=3):
    d=d.copy();d["date_utc"]=pd.to_datetime(d["date_utc"],utc=True,format="ISO8601")
    if d.date_utc.duplicated().any() or not d.date_utc.is_monotonic_increasing or not (d.date_utc==d.date_utc.dt.normalize()).all():raise ValueError("Require ordered unique UTC dates")
    if (d.date_utc.iloc[-1]-d.date_utc.iloc[0]).days>36600:raise ValueError("Date span exceeds 100 years")
    a=number(d,"precipitation_mm",True)
    if (a[np.isfinite(a)]<0).any() or not 1<=window<=30:raise ValueError("Invalid precipitation or window")
    d["precipitation_mm"]=a;d=d.set_index("date_utc").asfreq("D")
    d["rolling_mm"]=d.precipitation_mm.rolling(window,min_periods=window).sum()
    v=d.precipitation_mm.dropna()
    if v.empty:raise ValueError("No finite rainfall values")
    stats={"calendar_days":len(d),"valid_days":len(v),"missing_days":len(d)-len(v),"daily_p95_mm":v.quantile(.95),"daily_p99_mm":v.quantile(.99),"max_daily_mm":v.max(),"max_rolling_mm":d.rolling_mm.max()}
    return d.reset_index(),stats

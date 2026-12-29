"""Transparent research calculations, no operational cyclone/flood forecast."""
import math
import numpy as np
import pandas as pd
def vectors(speed,direction):
    s,d=np.asarray(speed,float),np.asarray(direction,float)
    if np.any(s<0) or np.any((d<0)|(d>360)):raise ValueError("Invalid wind")
    return -s*np.sin(np.deg2rad(d)), -s*np.cos(np.deg2rad(d))
def distance_km(y,x,a,b):
    p,q=np.deg2rad(y),np.deg2rad(a)
    z=np.sin((q-p)/2)**2+np.cos(p)*np.cos(q)*np.sin(np.deg2rad(b-x)/2)**2
    return 6371*2*np.arcsin(np.sqrt(np.clip(z,0,1)))
def bulk_evaporation(sst,air,rh,pressure,wind):
    """Neutral bulk mass flux in mm/day equivalent; negative = condensation."""
    s,t,h,p,w=np.broadcast_arrays(*[np.asarray(a,float) for a in (sst,air,rh,pressure,wind)])
    if np.any((s< -3)|(s>45)|(t< -90)|(t>65)|(h<0)|(h>100)|(p<100)|(p>1100)|(w<0)):raise ValueError("Invalid bulk inputs")
    sat=lambda T:6.112*np.exp(17.67*T/(T+243.5))
    e_s=.98*sat(s);e_a=h/100*sat(t)
    if np.any((e_s>=p)|(e_a>=p)):raise ValueError("Vapour pressure exceeds air pressure")
    q=lambda e:.622*e/(p-.378*e)
    rho=p*100/(287.05*(t+273.15)*(1+.61*q(e_a)))
    return 86400*rho*1.2e-3*w*(q(e_s)-q(e_a))
def coupled(weather,marine):
    a=pd.DataFrame(weather);b=pd.DataFrame(marine)
    d=a.merge(b,on=["time","site","requested_lat","requested_lon"],suffixes=("_air","_sea"),validate="one_to_one")
    d["separation_km"]=distance_km(d.lat_air,d.lon_air,d.lat_sea,d.lon_sea)
    d["offset_km"]=distance_km(d.requested_lat,d.requested_lon,d.lat_sea,d.lon_sea)
    req=["temperature_2m","relative_humidity_2m","surface_pressure","wind_speed_10m","wind_direction_10m","sea_surface_temperature"]
    d=d[(d.separation_km<=75)&(d.offset_km<=75)].dropna(subset=req).copy()
    d["evap_mm_day"]=bulk_evaporation(d.sea_surface_temperature,d.temperature_2m,d.relative_humidity_2m,d.surface_pressure,d.wind_speed_10m)
    d["u"],d["v"]=vectors(d.wind_speed_10m,d.wind_direction_10m)
    d["lat"]=d.lat_sea;d["lon"]=d.lon_sea
    return d
def heat_profile(depth,temp,bottom=100,ref=0,max_gap=50):
    """Layer heat relative to reference: rho=1025 kg/m³, cp=3990 J/(kg K).
    Interpolate within measured layer only; no extrapolation or smoothing of gaps.
    """
    z,t=np.asarray(depth,float),np.asarray(temp,float)
    if z.ndim!=1 or t.shape!=z.shape or len(z)<2 or not np.isfinite(z).all() or not np.isfinite(t).all():raise ValueError("Invalid profile")
    k=np.argsort(z);z,t=z[k],t[k]
    if z[0]<0 or np.any(np.diff(z)<=0) or z[0]>0 or bottom<=0 or z[-1]<bottom or np.any((t< -3)|(t>45)):raise ValueError("Need finite, unique depths spanning 0 to selected bottom; no extrapolation")
    n=int(np.searchsorted(z,bottom,side="left"))
    if np.max(np.diff(z[:n+1]))>max_gap:raise ValueError("Profile depth gap exceeds limit")
    tz=np.interp(bottom,z,t); zz=np.r_[z[z<bottom],bottom];tt=np.r_[t[z<bottom],tz]
    integrate=np.trapezoid if hasattr(np,"trapezoid") else np.trapz
    h=1025*3990*integrate(tt-ref,zz)
    return float(h)
def monthly_rain(rows):
    d=pd.DataFrame(rows);d["date"]=pd.to_datetime(d.time,utc=True)
    if d.duplicated(["site","date"]).any():raise ValueError("Duplicate daily records")
    d["month"]=d.date.dt.strftime("%Y-%m")
    out=[]
    for (site,m),g in d.groupby(["site","month"]):
        days=pd.Period(m).days_in_month
        if len(g)==days and g.precipitation_sum.notna().all():out.append(dict(site=site,month=m,rain_mm=float(g.precipitation_sum.sum())))
    return pd.DataFrame(out,columns=["site","month","rain_mm"])
def match_months(sst,rain,site,lag=0,anomaly=False):
    if not -12<=lag<=12:raise ValueError("Lag limit")
    s=pd.DataFrame(sst);s=s[s.site==site].copy();s["month"]=pd.PeriodIndex(pd.to_datetime(s.time),freq="M")+lag
    r=monthly_rain(rain);r=r[r.site==site].copy();r["month"]=pd.PeriodIndex(r.month,freq="M")
    d=s.merge(r,on=["site","month"],validate="one_to_one").dropna(subset=["sst_C","rain_mm"]).sort_values("month")
    if anomaly:
        # Remove SST climatology by original SST month, rainfall by matched rainfall month.
        sm=(d.month-lag).dt.month;rm=d.month.dt.month
        d["x"]=d.sst_C-d.groupby(sm).sst_C.transform("mean")
        d["y"]=d.rain_mm-d.groupby(rm).rain_mm.transform("mean")
    else:d["x"]=d.sst_C;d["y"]=d.rain_mm
    d["month"]=d.month.astype(str)
    corr=float(d.x.corr(d.y)) if len(d)>=12 and d.x.std()>1e-10 and d.y.std()>1e-10 else None
    return d,corr
def climatology(sst,rain,site):
    s=pd.DataFrame(sst);s=s[s.site==site].copy();s["calendar_month"]=pd.to_datetime(s.time).dt.month
    r=monthly_rain(rain);r=r[r.site==site].copy();r["calendar_month"]=pd.to_datetime(r.month).dt.month
    return s.groupby("calendar_month").sst_C.agg(["mean","count"]).add_suffix("_sst").join(r.groupby("calendar_month").rain_mm.agg(["mean","count"]).add_suffix("_rain"),how="outer")
def profile_csv(raw):
    import io
    if len(raw)>2_000_000:raise ValueError("Profile file exceeds 2 MB")
    d=pd.read_csv(io.BytesIO(raw));req={"profile_id","time_utc","lat","lon","depth_m","temperature_C","source"}
    if not req<=set(d) or not 1<len(d)<=20000 or d[list(req)].isna().any().any():raise ValueError("Required complete profile columns: "+", ".join(sorted(req)))
    d["time_utc"]=pd.to_datetime(d.time_utc,utc=True,errors="raise")
    for k in ("lat","lon","depth_m","temperature_C"):d[k]=pd.to_numeric(d[k],errors="raise")
    if not np.isfinite(d[["lat","lon","depth_m","temperature_C"]]).all().all() or not d.lat.between(-90,90).all() or not d.lon.between(-180,180).all() or not d.depth_m.ge(0).all() or not d.temperature_C.between(-3,45).all():raise ValueError("Invalid profile values")
    if d.duplicated(["profile_id","depth_m"]).any():raise ValueError("Duplicate depth")
    for _,g in d.groupby("profile_id"):
        if any(g[k].nunique()!=1 for k in ("time_utc","lat","lon","source")):raise ValueError("Mixed source/time/location within profile")
    return d

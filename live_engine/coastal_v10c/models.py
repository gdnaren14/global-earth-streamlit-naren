"""Conservative reference rainfall-runoff and strict user import schemas."""
import io, math
import numpy as np
import pandas as pd
def table(raw,required,max_rows=50000):
    if len(raw)>10_000_000:raise ValueError("CSV too large")
    df=pd.read_csv(io.BytesIO(raw))
    if not set(required)<=set(df) or df.empty or len(df)>max_rows:raise ValueError("Required nonempty CSV columns: "+", ".join(required))
    return df
def nums(df,cols):
    for c in cols:
        df[c]=pd.to_numeric(df[c],errors="raise")
        if not np.isfinite(df[c]).all():raise ValueError("Missing/nonfinite "+c)
def coord(df):
    nums(df,["lat","lon"])
    if not df.lat.between(-90,90).all() or not df.lon.between(-180,180).all():raise ValueError("Coordinates outside WGS84")
def required_text(df,cols):
    for k in cols:
        if df[k].isna().any() or df[k].astype(str).str.strip().eq("").any():raise ValueError("Required metadata: "+k)
def utc(df):
    if not df.time_utc.astype(str).str.contains(r"(?:Z|\+00:00)$",regex=True).all():raise ValueError("UTC required: timestamp ends Z or +00:00")
    df["time_utc"]=pd.to_datetime(df.time_utc,utc=True,errors="raise",format="mixed")
def reservoir(raw):
    req=["site","lat","lon","time_utc","level_m","datum","source"]
    df=table(raw,req);coord(df);nums(df,["level_m"]);required_text(df,["site","datum","source"]);utc(df)
    if df.duplicated(["site","datum","time_utc"]).any():raise ValueError("Duplicate observation")
    if {"storage_m3","capacity_m3"}<=set(df):
        nums(df,["storage_m3","capacity_m3"])
        if (df.storage_m3<0).any() or (df.capacity_m3<=0).any():raise ValueError("Invalid storage or capacity")
        df["storage_pct"]=100*df.storage_m3/df.capacity_m3
    return df.sort_values("time_utc")
def rainfall(raw):
    df=table(raw,["day_utc","rain_mm"],366)
    df["day_utc"]=pd.to_datetime(df.day_utc,format="%Y-%m-%d",errors="raise",utc=True)
    nums(df,["rain_mm"])
    if (df.rain_mm<0).any() or df.day_utc.duplicated().any():raise ValueError("Nonnegative unique daily rainfall required")
    df=df.sort_values("day_utc")
    if len(df)>1 and not (df.day_utc.diff().dropna()==pd.Timedelta(days=1)).all():raise ValueError("Consecutive daily data required; do not silently fill gaps")
    return df
def simulate(rain,area_km2,capacity_mm,initial_soil_mm,evap_mm_day,tau_days,initial_route_mm=0):
    """Daily soil bucket plus linear routing store, mm water-depth balance.
    Rain fills soil capacity, excess enters routing; evaporation removes available soil.
    Routed runoff release = (1-exp(-1/tau))*available store each day.
    """
    pars=[area_km2,capacity_mm,initial_soil_mm,evap_mm_day,tau_days,initial_route_mm]
    if not all(math.isfinite(float(x)) for x in pars):raise ValueError("Nonfinite model parameter")
    if area_km2<=0 or capacity_mm<=0 or not 0<=initial_soil_mm<=capacity_mm or evap_mm_day<0 or tau_days<=0 or initial_route_mm<0:raise ValueError("Invalid storage or routing parameters")
    r=np.asarray(rain,dtype=float)
    if r.ndim!=1 or not 1<=len(r)<=366 or (r<0).any() or not np.isfinite(r).all():raise ValueError("1–366 finite daily rainfall inputs")
    soil=float(initial_soil_mm);routing=float(initial_route_mm);alpha=-math.expm1(-1/tau_days);records=[]
    for day,p in enumerate(r):
        before=soil+routing
        available=soil+p;excess=max(0.,available-capacity_mm);soil=min(capacity_mm,available)
        actual_evap=min(soil,evap_mm_day);soil-=actual_evap;routing+=excess
        release=alpha*routing;routing-=release
        residual=before+p-actual_evap-release-soil-routing
        records.append((day+1,p,actual_evap,excess,soil,routing,release,release*area_km2*1000/86400,residual))
    return pd.DataFrame(records,columns=["day","rain_mm","evap_mm","excess_mm","soil_mm","routing_mm","outflow_mm","discharge_m3s","balance_error_mm"])
def tide_surge(raw):
    req=["time_utc","lat","lon","surge_m","tide_m","vertical_reference","surge_source","tide_source"]
    df=table(raw,req);coord(df);nums(df,["surge_m","tide_m"]);required_text(df,["vertical_reference","surge_source","tide_source"]);utc(df)
    if df.duplicated(["time_utc","lat","lon","vertical_reference"]).any():raise ValueError("Duplicate tide/surge sample")
    # Tide is referenced to stated datum, surge is a compatible model anomaly. Not coupling or a wave estimate.
    df["still_water_estimate_m"]=df.tide_m+df.surge_m
    return df.sort_values("time_utc")
def dam_points(raw):
    df=table(raw,["name","lat","lon","source"],50000);coord(df);required_text(df,["name","source"])
    if df.duplicated(["name","lat","lon"]).any():raise ValueError("Duplicate dam locations")
    return df

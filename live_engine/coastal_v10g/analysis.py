"""Ocean diagnostics, no operational navigation or flood forecasting."""
import numpy as np
import pandas as pd
def to_uv(speed,heading):
    """Compass direction TO, not meteorological wind FROM."""
    s,d=np.broadcast_arrays(np.asarray(speed,float),np.asarray(heading,float))
    if np.any(s<0) or np.any((d<0)|(d>360)):raise ValueError("Invalid current")
    return s*np.sin(np.deg2rad(d)),s*np.cos(np.deg2rad(d))
def speed(u,v):return np.hypot(u,v)
def region(df,name,requested=False):
    ranges={"Global":(-180,180,-80,80),"Arabian Sea":(48,78,4,26),"Bay of Bengal":(80,100,4,25),"Somali Current":(43,59,-4,13),"Equatorial Indian Ocean":(45,105,-5,5)}
    w,e,s,n=ranges[name];y="requested_lat" if requested else "lat";x="requested_lon" if requested else "lon"
    return df[df[x].between(w,e)&df[y].between(s,n)].copy()
def summarize_water(rows,threshold):
    """Hourly samples above user reference; no event return period or flood depth."""
    d=pd.DataFrame(rows);d=d.dropna(subset=["sea_level_height_msl"]).copy()
    if d.empty:return None,pd.DataFrame()
    d["valid_utc"]=pd.to_datetime(d.time,utc=True);d=d.sort_values("valid_utc")
    if d.valid_utc.duplicated().any():raise ValueError("Duplicate water level time")
    d["above"]=d.sea_level_height_msl>threshold
    # contiguous valid above-threshold hourly samples; missing hours break runs.
    new=(~d.above)|(~d.above.shift(fill_value=False))|(d.valid_utc.diff()!=pd.Timedelta(hours=1))
    d["run"]=new.cumsum()
    out=[]
    for _,q in d[d.above].groupby("run"):
        out.append(dict(first_utc=q.time.iloc[0],last_utc=q.time.iloc[-1],above_hourly_samples=len(q),peak_m=float(q.sea_level_height_msl.max())))
    ix=d.sea_level_height_msl.idxmax()
    return dict(peak_m=float(d.loc[ix,"sea_level_height_msl"]),peak_utc=str(d.loc[ix,"time"]),valid_samples=len(d),above_samples=int(d.above.sum()),minimum_m=float(d.sea_level_height_msl.min())),pd.DataFrame(out)
def thermal_contrast(rows):
    """Offshore minus coastal SST, paired on identical date; descriptive proxy."""
    d=pd.DataFrame(rows)
    if d.empty:return d
    if d.duplicated(["time","site","role"]).any():raise ValueError("Duplicate paired record")
    x=d.pivot(index=["time","site"],columns="role",values="sst_C").reset_index()
    if not {"coast","offshore"}<=set(x):return pd.DataFrame(columns=["time","site","coast","offshore","offshore_minus_coast_C"])
    x=x.dropna(subset=["coast","offshore"]);x["offshore_minus_coast_C"]=x.offshore-x.coast
    return x
def eddy_candidates(lat,lon,sla,radius=4,min_relief=.01):
    """Local native-grid height extrema and surrounding-square relief, not validated eddy tracks.
    Strict unique center max/min, entire square valid, all outer ring values lower/higher.
    """
    y,x=np.asarray(lat,float),np.asarray(lon,float);z=np.asarray(sla,float)
    if z.shape!=(len(y),len(x)) or radius<1 or min_relief<0 or len(y)<2*radius+1 or len(x)<2*radius+1:raise ValueError("Bad grid/window")
    if not (np.all(np.diff(y)>0) and np.all(np.diff(x)>0)):raise ValueError("Axes must increase")
    n=2*radius+1;w=np.lib.stride_tricks.sliding_window_view(z,(n,n))
    finite=np.isfinite(w).all(axis=(-1,-2))
    center=w[:,:,radius,radius]
    # Outer ring only, not center. Strict extrema over the entire square.
    ring=np.ones((n,n),bool);ring[1:-1,1:-1]=False
    neighbors=np.ones((n,n),bool);neighbors[radius,radius]=False
    other=w[:,:,neighbors];outer=w[:,:,ring]
    high=finite&(center>np.max(np.where(np.isfinite(other),other,-np.inf),axis=-1))
    low=finite&(center<np.min(np.where(np.isfinite(other),other,np.inf),axis=-1))
    relief_high=center-np.max(np.where(np.isfinite(outer),outer,-np.inf),axis=-1)
    relief_low=np.min(np.where(np.isfinite(outer),outer,np.inf),axis=-1)-center
    rows=[]
    for typ,ok,relief in [("high",high,relief_high),("low",low,relief_low)]:
        for i,j in zip(*np.where(ok&(relief>=min_relief))):
            a,b=float(y[i+radius]),float(x[j+radius])
            if abs(a)<3:continue
            rows.append(dict(lat=a,lon=b,kind=typ,sla_m=round(float(center[i,j]),5),ring_relief_m=round(float(relief[i,j]),5)))
    return sorted(rows,key=lambda r:r["ring_relief_m"],reverse=True)
def persistent_categories(rows,days=5):
    """Consecutive positive-category streak ending on latest available day.
    Missing/masked day resets a streak. Not a full Hobday event detector.
    """
    d=pd.DataFrame(rows)
    if d.empty:return d
    d["date"]=pd.to_datetime(d.time,utc=True).dt.floor("D")
    if d.duplicated(["grid","lat","lon","date"]).any():raise ValueError("Duplicate cell/day")
    last=d.date.max();q=d[d.date==last].copy()
    lookup={(r.grid,r.lat,r.lon,r.date):r.category for r in d.itertuples()}
    streak=[]
    span=(last-d.date.min()).days+1
    for r in q.itertuples():
        n=0
        for i in range(span):
            v=lookup.get((r.grid,r.lat,r.lon,last-pd.Timedelta(days=i)),0)
            if v<=0:break
            n+=1
        streak.append(n)
    q["positive_streak_days"]=streak;q["at_least_5_days"]=q.positive_streak_days>=days
    return q.drop(columns="date")
def salinity_csv(raw):
    """Authorized, normalized practical-salinity samples. Require explicit UTC and source."""
    import io
    if not 0<len(raw)<=4_000_000:raise ValueError("CSV limit 4 MB")
    d=pd.read_csv(io.BytesIO(raw));req={"time_utc","lat","lon","salinity","source"}
    if not req<=set(d) or not 1<=len(d)<=50000 or d[list(req)].isna().any().any():raise ValueError("Required columns: "+", ".join(sorted(req)))
    if not d.time_utc.astype(str).str.match(r".*(Z|\+00:00)$").all():raise ValueError("Use explicit UTC timestamps ending Z or +00:00")
    dt=pd.to_datetime(d.time_utc,utc=True,errors="raise")
    d["time"]=dt.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    for k in ("lat","lon","salinity"):d[k]=pd.to_numeric(d[k],errors="raise")
    if not np.isfinite(d[["lat","lon","salinity"]]).all().all() or not d.lat.between(-90,90).all() or not d.lon.between(-180,180).all() or not d.salinity.between(0,45).all():raise ValueError("Bad coordinates or practical salinity")
    if d.source.astype(str).str.strip().eq("").any() or d.duplicated(["time","lat","lon"]).any():raise ValueError("Source required; no duplicate cell/time")
    return d[["time","lat","lon","salinity","source"]]

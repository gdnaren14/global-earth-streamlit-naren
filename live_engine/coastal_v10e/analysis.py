"""Pure scientific reference calculations. No learned or operational flood prediction."""
import math
import numpy as np
import pandas as pd
from . import providers as p

def frame(s,v):
    d=pd.DataFrame({"time_utc":pd.to_datetime(s["time_utc"],utc=True,format="ISO8601"),v:pd.to_numeric(pd.Series(s["values"][v]),errors="raise")})
    return d
def regular(d,value,hourly=False):
    if d.empty or len(d)>100000:raise ValueError("1–100,000 time records required")
    a=d[["time_utc",value]].copy()
    a["time_utc"]=pd.to_datetime(a.time_utc,utc=True,format="ISO8601")
    a[value]=pd.to_numeric(a[value],errors="raise")
    if a.time_utc.isna().any() or not a.time_utc.is_monotonic_increasing or a.time_utc.duplicated().any():raise ValueError("Ordered unique finite timestamps required")
    if (a.time_utc.iloc[-1]-a.time_utc.iloc[0])>pd.Timedelta(days=3660):raise ValueError("Maximum span ten years")
    if not (a.time_utc==a.time_utc.dt.floor("h" if hourly else "D")).all():raise ValueError("Expected whole UTC hour or date")
    ar=a[value].to_numpy(float)
    if np.isinf(ar).any() or np.any(ar[np.isfinite(ar)]<0):raise ValueError("Precipitation must be nonnegative or missing")
    return a.set_index("time_utc").asfreq("h" if hourly else "D")
def seasonal(d,months):
    if not months or not set(months)<=set(range(1,13)):raise ValueError("Invalid months")
    a=regular(d,"precipitation_sum");a=a[a.index.month.isin(months)]
    # Require a full set of selected calendar days for the specific year.
    years=sorted(set(a.index.year));rows=[]
    for y in years:
        q=a[a.index.year==y].precipitation_sum;expected=sum(pd.Period(f"{y}-{m:02d}").days_in_month for m in set(months))
        observed=int(q.notna().sum())
        rows.append(dict(year=y,expected_days=expected,valid_days=observed,coverage=observed/expected,partial_sum_mm=q.sum(min_count=1),complete_sum_mm=q.sum() if observed==expected else np.nan))
    return pd.DataFrame(rows,columns=["year","expected_days","valid_days","coverage","partial_sum_mm","complete_sum_mm"])
def monthly(d):
    a=regular(d,"precipitation_sum");v=a.precipitation_sum
    r=v.resample("MS");out=pd.DataFrame({"valid_days":r.count(),"partial_sum_mm":r.sum(min_count=1)})
    out["expected_days"]=out.index.days_in_month
    out["rainfall_mm"]=out.partial_sum_mm.where(out.valid_days==out.expected_days)
    return out.reset_index()
def extremes(d,threshold=50,window=3):
    if not math.isfinite(threshold) or threshold<0 or not 1<=window<=30:raise ValueError("Invalid threshold or window")
    a=regular(d,"precipitation_sum");v=a.precipitation_sum;a["rolling_mm"]=v.rolling(window,min_periods=window).sum()
    good=v.dropna()
    if good.empty:raise ValueError("No valid precipitation")
    # Missing hours/days interrupt event continuity. Events are descriptive threshold runs.
    hit=v.ge(threshold)&v.notna();groups=hit.ne(hit.shift(fill_value=False)).cumsum();events=[]
    for _,g in a[hit].groupby(groups[hit]):
        events.append(dict(start_utc=g.index[0],end_utc=g.index[-1],days=len(g),total_mm=g.precipitation_sum.sum(),peak_mm=g.precipitation_sum.max()))
    stats=dict(valid_days=len(good),missing_days=len(v)-len(good),p95_mm=good.quantile(.95),p99_mm=good.quantile(.99),max_day_mm=good.max(),max_rolling_mm=a.rolling_mm.max(),threshold_days=int(hit.sum()))
    return a.reset_index(),stats,pd.DataFrame(events,columns=["start_utc","end_utc","days","total_mm","peak_mm"])
def transect(obj,months):
    rows=[]
    for x in obj["series"]:
        d=seasonal(frame(x,"precipitation_sum"),months)
        if len(d)!=1:raise ValueError("Transect expects one calendar year")
        r=d.iloc[0]
        rows.append(dict(site=x["site"],longitude=x["grid"][1],latitude=x["grid"][0],provider_elevation_m=x["provider_elevation_m"],rainfall_mm=r.complete_sum_mm,valid_days=r.valid_days,expected_days=r.expected_days))
    return pd.DataFrame(rows).sort_values("longitude")
def moisture(t,rh,speed,direction,pressure):
    """Water-vapour mass fraction approximation, using saturation over liquid water.
    Input °C, %, m/s, meteorological FROM degrees and hPa. Returns q (kg/kg), q*u,q*v."""
    t,rh,speed,direction,pressure=np.broadcast_arrays(*[np.asarray(z,float) for z in (t,rh,speed,direction,pressure)])
    ok=np.isfinite(t)&np.isfinite(rh)&np.isfinite(speed)&np.isfinite(direction)&np.isfinite(pressure)&(t>=-90)&(t<=60)&(rh>=0)&(rh<=100)&(speed>=0)&(direction>=0)&(direction<=360)&(pressure>0)
    simple=np.where(ok,t,0.)
    e=(rh/100)*6.112*np.exp(17.67*simple/(simple+243.5));ok&=(e<pressure)
    with np.errstate(divide="ignore",invalid="ignore"):
        q=np.where(ok,0.622*e/(pressure-0.378*e),np.nan)
    r=np.deg2rad(direction)
    return q,q*(-speed*np.sin(r)),q*(-speed*np.cos(r))
def partial_transport(obj):
    rows=[]
    for s in obj["series"]:
        x=s["values"];sp=np.asarray(x["surface_pressure"],float)
        qu=[];qv=[];quant=[]
        for h in p.PRESSURES:
            q,u,v=moisture(x[f"temperature_{h}hPa"],x[f"relative_humidity_{h}hPa"],x[f"wind_speed_{h}hPa"],x[f"wind_direction_{h}hPa"],h)
            good=np.isfinite(sp)&(sp>=h)
            qu.append(np.where(good,u,np.nan));qv.append(np.where(good,v,np.nan));quant.append(np.where(good,q,np.nan))
        # Trapezoidal integration from 500 to 850 hPa; Pa/g -> kg per metre per second.
        # No extrapolation into the lower or upper troposphere, no full-column IVT claim.
        a,b,c=[np.stack(z[::-1]) for z in (qu,qv,quant)]
        pressure_pa=np.array(p.PRESSURES[::-1])*100
        def trapez(z):return np.sum((z[1:]+z[:-1])*np.diff(pressure_pa)[:,None]/2,axis=0)/9.80665
        u,v,pw=trapez(a),trapez(b),trapez(c)
        for i,time in enumerate(s["time_utc"]):
            rows.append(dict(site=s["site"],time_utc=pd.Timestamp(time,tz="UTC"),latitude=s["grid"][0],longitude=s["grid"][1],partial_east_kg_m_s=u[i],partial_north_kg_m_s=v[i],partial_magnitude_kg_m_s=np.hypot(u[i],v[i]),partial_pw_kg_m2=pw[i],tcwv_kg_m2=x["total_column_integrated_water_vapour"][i]))
    return pd.DataFrame(rows)
def scenario_input(d):
    r=regular(d,"rain_mm",True)
    if r.empty or len(r)>744 or r.rain_mm.isna().any():raise ValueError("Provide 1–744 consecutive valid hourly intervals")
    return r.reset_index()
def runoff_reference(d,area,loss,tau):
    if not np.isfinite([area,loss,tau]).all() or area<=0 or loss<0 or tau<=0:raise ValueError("Invalid scenario parameters")
    a=scenario_input(d);store=0.;rows=[]
    for z in a.rain_mm:
        lost=min(loss,z);effective=z-lost;available=store+effective;out=available*(-math.expm1(-1/tau));store=available-out
        rows.append((lost,effective,out,store,out*area*1000/3600))
    return a.join(pd.DataFrame(rows,columns=["loss_mm","effective_mm","routed_out_mm","storage_mm","reference_discharge_m3s"]))
def waterlogging_reference(d,impervious,loss,drain,capacity):
    if not np.isfinite([impervious,loss,drain,capacity]).all() or not 0<=impervious<=1 or min(loss,drain,capacity)<0:raise ValueError("Invalid scenario inputs")
    a=scenario_input(d);store=0.;rows=[]
    for z in a.rain_mm:
        lost=(1-impervious)*min(z,loss);effective=z-lost;available=store+effective;removed=min(available,drain);remaining=available-removed;overflow=max(0.,remaining-capacity);store=remaining-overflow
        rows.append((lost,effective,removed,overflow,store))
    return a.join(pd.DataFrame(rows,columns=["loss_mm","effective_mm","drained_mm","overflow_mm","storage_equivalent_mm"]))
def haversine(y,x,Y,X):
    y,x,Y,X=map(np.deg2rad,np.broadcast_arrays(y,x,Y,X));a=np.sin((Y-y)/2)**2+np.cos(y)*np.cos(Y)*np.sin((X-x)/2)**2
    return 6371.0088*2*np.arcsin(np.sqrt(np.clip(a,0,1)))
def cyclone_rain(track,series,radius):
    if not math.isfinite(radius) or not 1<=radius<=2000:raise ValueError("Radius range")
    t=track.copy();t["day"]=pd.to_datetime(t.ISO_TIME,utc=True,format="ISO8601").dt.normalize()
    y,x=series["grid"];t["distance_km"]=haversine(y,x,t.LAT,t.LON)
    r=frame(series,"precipitation_sum");r["day"]=r.time_utc.dt.normalize();m=t.groupby("day").distance_km.min()
    r=r.merge(m.rename("min_sampled_track_distance_km"),on="day",how="left");r["within_radius"]=(r.min_sampled_track_distance_km<=radius).where(r.min_sampled_track_distance_km.notna())
    return r.drop(columns="day")
def compound(weather,marine,rain_cut,level_cut):
    if not np.isfinite([rain_cut,level_cut]).all() or rain_cut<0:raise ValueError("Invalid thresholds")
    rain=frame(weather,"precipitation").rename(columns={"precipitation":"rain_mm"});sea=frame(marine,"sea_level_height_msl");waves=frame(marine,"wave_height")
    for d in (rain,sea,waves):
        if d.time_utc.duplicated().any() or d.time_utc.isna().any():raise ValueError("Duplicate/missing timestamps")
    a=rain.merge(sea,on="time_utc",how="inner",validate="one_to_one").merge(waves,on="time_utc",how="inner",validate="one_to_one").sort_values("time_utc")
    a["paired_valid"]=a.rain_mm.notna()&a.sea_level_height_msl.notna()
    a["joint_threshold_exceedance"]=(a.rain_mm.ge(rain_cut)&a.sea_level_height_msl.ge(level_cut)).where(a.paired_valid)
    return a

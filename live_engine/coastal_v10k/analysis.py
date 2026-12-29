"""Exploratory marine-pollution analysis. Keep observations, model and screening separate."""
import math,io
from datetime import datetime,timezone
import numpy as np,pandas as pd
from .providers import REGIONS,point
def frame(o):return pd.DataFrame(o['rows'])
def region(d,name):
    w,e,s,n=REGIONS[name];return d[d.lon.between(w,e)&d.lat.between(s,n)].copy()
def micro_filter(d,medium,unit,method=None,years=None,region_name='Global'):
    q=region(d,region_name);q=q[(q.medium==medium)&(q.unit==unit)]
    if method is not None:q=q[q.method==method]
    if years is not None:q=q[q.date.str[:4].astype(int).between(*years)]
    return q.copy()
def count_timeline(d):
    if d.empty:return pd.DataFrame(columns=['year','records','numeric_records','median'])
    q=d.copy();q['year']=q.date.str[:4].astype(int)
    return q.groupby('year').value.agg(records='size',numeric_records='count',median='median').reset_index()
def ranked_rivers(d,n=100):
    if n<1:raise ValueError('n must be positive')
    return d.sort_values(['tonnes_per_year','id'],ascending=[False,True]).head(n).copy()
def load_csv(raw,cols,nmax=100000):
    if not raw or len(raw)>8_000_000:raise ValueError('Empty or oversized CSV (8 MB limit)')
    d=pd.read_csv(io.BytesIO(raw))
    if not set(cols).issubset(d.columns) or not 0<len(d)<=nmax:raise ValueError('Required columns or row count invalid')
    return d[cols].copy()
def numeric(d,k,lo,hi):
    v=pd.to_numeric(d[k],errors='raise')
    if not np.isfinite(v.to_numpy(float)).all() or (~v.between(lo,hi)).any():raise ValueError('Invalid numeric field: '+k)
    d[k]=v
def geo(d):
    numeric(d,'lat',-90.,90.);numeric(d,'lon',-180.,180.)
def textfield(d,k,n=160):
    if d[k].isna().any():raise ValueError('Missing '+k)
    d[k]=d[k].astype(str).str.strip()
    if (~d[k].str.len().between(1,n)).any() or d[k].str.contains(r'[\x00-\x1f]',regex=True).any():raise ValueError('Invalid '+k)
def datetimes(d,k):
    # Explicit timezone required; never silently interpret local times as UTC.
    s=d[k].astype(str)
    if not s.str.contains(r'(?:Z|[+-]\d\d:\d\d)$',regex=True).all():raise ValueError('Explicit UTC offset required in '+k)
    t=pd.to_datetime(s,utc=True,errors='raise',format='mixed')
    if t.isna().any() or (t>pd.Timestamp.now(tz='UTC')).any():raise ValueError('Invalid/future sample time')
    d[k]=t.dt.strftime('%Y-%m-%dT%H:%M:%SZ')
def sar_screen(raw,drop_db=5):
    """A local single-scene low-backscatter screening, not oil detection.
    User must provide calibrated dB plus independently prepared water mask."""
    if not 1<=drop_db<=20:raise ValueError('Contrast threshold 1–20 dB')
    d=load_csv(raw,['lat','lon','sigma0_db','water_mask']);geo(d)
    numeric(d,'sigma0_db',-80,30);numeric(d,'water_mask',0,1)
    if not d.water_mask.isin([0,1]).all() or d.duplicated(['lat','lon']).any():raise ValueError('Mask must be binary and coordinates unique')
    q=d[d.water_mask==1].copy()
    if len(q)<20:raise ValueError('At least 20 independently masked valid water cells required')
    med=float(q.sigma0_db.median())
    q['contrast_below_water_median_db']=med-q.sigma0_db;q['candidate']=q.contrast_below_water_median_db>=drop_db
    return q,med
def beach_csv(raw):
    d=load_csv(raw,['survey_id','time_utc','lat','lon','transect_m','category','item_count'])
    geo(d);datetimes(d,'time_utc')
    for k in ('survey_id','category'):textfield(d,k)
    numeric(d,'transect_m',1,10000);numeric(d,'item_count',0,1e7)
    if not (d.item_count%1==0).all() or d.duplicated(['survey_id','category']).any():raise ValueError('Counts must be integers; duplicate survey category')
    for k in ['time_utc','lat','lon','transect_m']:
        if (d.groupby('survey_id')[k].nunique()>1).any():raise ValueError('Inconsistent survey metadata: '+k)
    d['items_per_100m']=100*d.item_count/d.transect_m
    return d
def discharge_csv(raw):
    d=load_csv(raw,['sample_id','time_utc','lat','lon','analyte','concentration_mg_l','flow_m3_s','source'])
    geo(d);datetimes(d,'time_utc')
    for k in ('sample_id','analyte','source'):textfield(d,k)
    numeric(d,'concentration_mg_l',0,1e6);numeric(d,'flow_m3_s',0,1e6)
    if d.duplicated(['sample_id','analyte']).any():raise ValueError('Duplicate analyte sample')
    d['instantaneous_load_kg_day']=86.4*d.concentration_mg_l*d.flow_m3_s
    return d
def transport(q,c,travel_h,half_life_h,retention):
    vals=(q,c,travel_h,half_life_h,retention)
    if not all(math.isfinite(float(x)) for x in vals) or min(q,c,travel_h)<0 or half_life_h<=0 or not 0<=retention<=1:raise ValueError('Invalid tracer input')
    initial=86.4*q*c;retained=initial*retention;remaining=(initial-retained)*math.exp(-math.log(2)*travel_h/half_life_h)
    return dict(source_kg_day=initial,retained_kg_day=retained,decayed_kg_day=initial-retained-remaining,delivered_kg_day=remaining)
def advance(lat,lon,east,north,seconds):
    lat,lon=point(lat,lon)
    if not all(math.isfinite(float(v)) for v in (east,north,seconds)) or seconds<0:raise ValueError('Invalid velocity/time')
    if east==north==0:return lat,lon
    dist=math.hypot(east,north)*seconds/6371008.8;theta=math.atan2(east,north);y,x=math.radians(lat),math.radians(lon)
    yn=math.asin(max(-1,min(1,math.sin(y)*math.cos(dist)+math.cos(y)*math.sin(dist)*math.cos(theta))))
    xn=x+math.atan2(math.sin(theta)*math.sin(dist)*math.cos(y),math.cos(dist)-math.sin(y)*math.sin(yn))
    return math.degrees(yn),(math.degrees(xn)+180)%360-180
def drift(lat,lon,ue,vn,we,wn,windage,hours):
    if not all(math.isfinite(float(v)) for v in (ue,vn,we,wn,windage,hours)) or not 0<=windage<=.1 or not 1<=hours<=72 or int(hours)!=hours or max(abs(ue),abs(vn))>5 or max(abs(we),abs(wn))>40:raise ValueError('Invalid scenario')
    lat,lon=point(lat,lon);u=ue+windage*we;v=vn+windage*wn
    rows=[dict(hour=0,lat=lat,lon=lon,step_path_km=0.)]
    for i in range(1,int(hours)+1):
        lat,lon=advance(lat,lon,u,v,3600);rows.append(dict(hour=i,lat=lat,lon=lon,step_path_km=math.hypot(u,v)*3.6*i))
    return pd.DataFrame(rows)

"""Datum-aware analysis. Research tools, not operational coastal hazard forecasts."""
import io,math
from collections import deque
import numpy as np
import pandas as pd
def frames(obj,strict=True):
    o=pd.DataFrame(obj['obs']);p=pd.DataFrame(obj['pred'])
    if strict:
        # Exclude unknown quality and nonzero tolerance flags. First 6-min flag is
        # number of outlier samples, not a binary rejection; retain it in table.
        def usable(r):
            q=r['quality'];f=str(r['flags']).split(',')
            return q in ('preliminary','verified') and (all(x=='0' for x in f[1:]) if len(f)==4 else all(x=='0' for x in f))
        o=o[o.apply(usable,axis=1)]
    return o,p
def matched(obj,strict=True):
    o,p=frames(obj,strict);q=o.merge(p[['time','value_m']],on='time',how='inner',validate='one_to_one',suffixes=('_obs','_pred'))
    q=q.rename(columns={'value_m_obs':'observed_m','value_m_pred':'predicted_m'});q['residual_m']=q.observed_m-q.predicted_m
    return q
def stats(q):
    if q.empty:return None
    r=np.asarray(q.residual_m,float)
    return dict(n=len(r),bias_m=float(r.mean()),mae_m=float(np.abs(r).mean()),rmse_m=float(np.sqrt(np.mean(r*r))),max_residual_m=float(r.max()))
def extremes(q,threshold=0.5):
    if q.empty:return None
    v=q['observed_m'].to_numpy(float)
    return dict(n=len(v),min_m=float(v.min()),max_m=float(v.max()),p95_m=float(np.quantile(v,.95)),p99_m=float(np.quantile(v,.99)),above_samples=int((v>threshold).sum()),peak_utc=str(q.iloc[int(v.argmax())].time))
def annual_rlr(rows):
    d=pd.DataFrame(rows)
    if d.empty:return pd.DataFrame(columns=['year','annual_mm','months'])
    d=d[d.flag=='000'].copy();d['year']=d.month.str[:4].astype(int)
    q=d.groupby('year').rlr_mm.agg(annual_mm='mean',months='count').reset_index()
    return q[q.months==12].reset_index(drop=True)
def trend(q):
    if len(q)<10 or q.year.max()-q.year.min()<10:return None
    x=q.year.to_numpy(float);y=q.annual_mm.to_numpy(float);xm=x.mean();ym=y.mean()
    slope=float(np.dot(x-xm,y-ym)/np.dot(x-xm,x-xm))
    return dict(rate_mm_year=slope,first_year=int(x.min()),last_year=int(x.max()),years=len(x),fit=ym+slope*(x-xm))
def pressure_response(hpa,rho=1025.,reference=1013.25):
    if not 850<=hpa<=1080 or not 1000<=rho<=1035:raise ValueError('Outside educational pressure/density bounds')
    return (reference-hpa)*100/(rho*9.80665)
def connected_inundation(elevation,seed,level):
    z=np.asarray(elevation,float);s=np.asarray(seed,bool)
    if z.ndim!=2 or s.shape!=z.shape or z.size>40_000 or not math.isfinite(level):raise ValueError('Invalid grid')
    low=np.isfinite(z)&(z<=level);wet=np.zeros(z.shape,bool);queue=deque(zip(*np.where(s&low)))
    for i,j in queue:wet[i,j]=True
    ny,nx=z.shape
    while queue:
        i,j=queue.popleft()
        for a,b in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
            if 0<=a<ny and 0<=b<nx and low[a,b] and not wet[a,b]:wet[a,b]=True;queue.append((a,b))
    return wet,np.where(wet,np.maximum(0,level-z),np.nan)
def demo_grid():
    # Analytic, hypothetical coastal transect with ridge and isolated depression.
    y,x=np.mgrid[0:65,0:100];z=-1.0+0.045*x+0.18*np.sin(y/8)
    z+=1.8*np.exp(-((x-36)/4)**2)*((y<25)|(y>36))
    z-=2*np.exp(-((x-68)/9)**2-((y-48)/10)**2)
    seed=np.zeros(z.shape,bool);seed[:,0]=True
    return z,seed
def parse_dem(raw):
    if len(raw)>3_000_000:raise ValueError('CSV too large')
    d=pd.read_csv(io.BytesIO(raw))
    if list(d.columns)!=['row','col','elevation_m','sea_seed']:raise ValueError('Expected row,col,elevation_m,sea_seed')
    for c in ('row','col','sea_seed'):d[c]=pd.to_numeric(d[c],errors='raise')
    if not len(d) or len(d)>40000 or d[['row','col','sea_seed']].isna().any().any() or (d[['row','col']]<0).any().any() or not np.equal(d[['row','col']]%1,0).all().all() or not d.sea_seed.isin([0,1]).all():raise ValueError('Invalid DEM index/seed')
    n,m=int(d.row.max())+1,int(d.col.max())+1
    if n*m!=len(d) or d.duplicated(['row','col']).any() or n>200 or m>200:raise ValueError('Provide complete rectangular grid up to 200×200, no duplicate cells')
    d=d.sort_values(['row','col']);z=pd.to_numeric(d.elevation_m,errors='coerce').to_numpy().reshape(n,m);s=d.sea_seed.to_numpy(bool).reshape(n,m)
    if not s.any() or np.isinf(z).any() or not np.isfinite(z[s]).all():raise ValueError('Valid sea-seed cells required')
    return z,s
def import_forecast(raw,station,datum):
    if len(raw)>2_000_000:raise ValueError('Forecast CSV too large')
    d=pd.read_csv(io.BytesIO(raw),dtype={'station_id':str,'datum':str})
    if set(d.columns)!={'station_id','datum','valid_utc','issue_utc','forecast_m'} or d.empty:raise ValueError('CSV columns do not match template')
    if not d.station_id.eq(station).all() or not d.datum.eq(datum).all():raise ValueError('Station or vertical datum mismatch')
    for k in ('valid_utc','issue_utc'):
        if not d[k].astype(str).str.endswith('Z').all():raise ValueError('Explicit UTC Z timestamps required')
        d[k]=pd.to_datetime(d[k],utc=True,errors='raise')
    if (d.issue_utc>d.valid_utc).any() or d.valid_utc.duplicated().any():raise ValueError('Issue must precede valid time; one forecast per valid time')
    d.forecast_m=pd.to_numeric(d.forecast_m,errors='raise')
    if not np.isfinite(d.forecast_m).all() or (d.forecast_m.abs()>20).any():raise ValueError('Invalid water levels')
    d['lead_h']=(d.valid_utc-d.issue_utc).dt.total_seconds()/3600
    d['time']=d.valid_utc.dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    return d
def compare_forecast(obj,d,strict=True):
    o,_=frames(obj,strict);q=o[['time','value_m']].merge(d[['time','forecast_m','lead_h']],on='time',validate='one_to_one')
    q=q.rename(columns={'value_m':'observed_m'});q['residual_m']=q.observed_m-q.forecast_m
    return q
def import_local(raw):
    if len(raw)>2_000_000:raise ValueError('Local CSV too large')
    d=pd.read_csv(io.BytesIO(raw))
    if set(d.columns)!={'time_utc','observed_m','predicted_m','datum','source'} or d.empty:raise ValueError('CSV columns do not match template')
    if d.datum.nunique()!=1 or d.source.nunique()!=1 or d[['datum','source']].isna().any().any():raise ValueError('One documented datum and source required')
    if not d.time_utc.astype(str).str.endswith('Z').all():raise ValueError('UTC Z timestamps required')
    d['time']=pd.to_datetime(d.time_utc,utc=True,errors='raise').dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    if d.time.duplicated().any():raise ValueError('Duplicate timestamps')
    for k in ('observed_m','predicted_m'):
        d[k]=pd.to_numeric(d[k],errors='raise')
        if not np.isfinite(d[k]).all() or (d[k].abs()>20).any():raise ValueError('Invalid water levels')
    d['residual_m']=d.observed_m-d.predicted_m
    return d.sort_values('time')

"""Descriptive regional contrasts and paired series, not source attribution."""
import numpy as np
from .ingest import validate
def region_mean(c,box,min_pixels=3):
    validate(c);west,south,east,north=map(float,box)
    if not -180<=west<east<=180 or not -90<=south<north<=90:raise ValueError('Valid non-crossing bounding box required')
    mask=(c.y[:,None]>=south)&(c.y[:,None]<=north)&(c.x[None,:]>=west)&(c.x[None,:]<=east)
    if mask.sum()<min_pixels:raise ValueError('Insufficient grid pixels in region')
    a=c.values[:,mask];m=np.isfinite(a);n=m.sum(1)
    mean=np.divide(np.where(m,a,0).sum(1),n,out=np.full(len(n),np.nan),where=n>=min_pixels)
    return mean,n,int(mask.sum())
def paired_levels(d,los,levels):
    """Exact date alignment only. Correlation is descriptive; no causality or significance."""
    a=np.asarray(los,float);b=np.asarray([levels.get(x,np.nan) for x in d],float)
    if a.shape!=b.shape:raise ValueError('Series mismatch')
    m=np.isfinite(a)&np.isfinite(b)
    if m.sum()<5 or np.std(a[m])<1e-12 or np.std(b[m])<1e-12:raise ValueError('Need ≥5 paired, nonconstant observations')
    r=float(np.corrcoef(a[m],b[m])[0,1])
    return {'paired_epochs':int(m.sum()),'pearson_r':r,'dates':[d[i] for i in np.where(m)[0]],'los_m':a[m].tolist(),'water_level_m':b[m].tolist(),'warning':'Descriptive correlation only; shared trends, sampling and other factors confound interpretation. No induced seismicity classification.'}

def event_counts(d,events,box,min_mag=2.5):
    """Counts user-supplied catalogue events in successive UTC acquisition-day intervals."""
    from datetime import datetime,timezone
    from .timeseries import dates
    dt=dates(d);west,south,east,north=map(float,box)
    if not -180<=west<east<=180 or not -90<=south<north<=90 or not np.isfinite(min_mag):raise ValueError('Invalid region or magnitude threshold')
    if len(events)>100_000:raise ValueError('Too many catalogue rows')
    counts=np.zeros(len(dt)-1,dtype=int)
    for e in events:
        t=datetime.fromisoformat(str(e['time_utc']).replace('Z','+00:00'))
        if t.tzinfo is None:raise ValueError('UTC offset required on event timestamps')
        day=t.astimezone(timezone.utc).date();lon,lat,mag=map(float,(e['lon'],e['lat'],e['mag']))
        if not np.isfinite([lon,lat,mag]).all() or not -180<=lon<=180 or not -90<=lat<=90:raise ValueError('Invalid event record')
        if west<=lon<=east and south<=lat<=north and mag>=min_mag:
            k=np.searchsorted(dt,day,side='right')-1
            if 0<=k<len(counts):counts[k]+=1
    return counts

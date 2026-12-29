"""Scientific research summaries without making ecological or public-health diagnoses."""
import numpy as np,pandas as pd,io,math
def gmw_delta(df,start=1996,end=2020):
    if start>=end:raise ValueError('Start epoch must precede end epoch')
    a=df[df.year==start][['code','name','area_km2']].rename(columns={'area_km2':'start_km2'})
    b=df[df.year==end][['code','area_km2']].rename(columns={'area_km2':'end_km2'})
    x=a.merge(b,on='code',validate='one_to_one');x['change_km2']=x.end_km2-x.start_km2
    x['change_pct']=np.divide(x.change_km2,x.start_km2,out=np.full(len(x),np.nan),where=x.start_km2.to_numpy()>0)*100
    return x
def fsi_delta(df):
    x=df.copy();x['computed_change_km2']=x.area_2023_km2-x.area_2021_km2
    if not np.allclose(x.computed_change_km2,x.change_km2,atol=.011):raise ValueError('Inconsistent FSI totals')
    return x
def gmw_masks(ar,m):
    a,b=ar['classes_1996'],ar['classes_2020'];s=m['sources'];t=s[0]['transform']
    if a.ndim!=2 or a.shape!=b.shape or list(a.shape)!=s[0]['shape'] or s[0]['transform']!=s[1]['transform'] or not set(np.unique(a))<={0,1} or not set(np.unique(b))<={0,1}:raise ValueError('Incompatible raster pair')
    if t[1]!=0 or t[3]!=0 or t[0]<=0 or t[4]>=0:raise ValueError('Unexpected geographic affine transform')
    lon=t[2]+t[0]*(np.arange(a.shape[1])+.5);lat=t[5]+t[4]*(np.arange(a.shape[0])+.5)
    # Pixel area using authalic sphere; precise to typical raster uncertainties for display, not official area estimate.
    rr=6371008.8;row_area=rr**2*np.radians(t[0])*np.abs(np.sin(np.radians(lat-t[4]/2))-np.sin(np.radians(lat+t[4]/2)))/1e6
    state=(a.astype('uint8')<<1)|b.astype('uint8');stats={}
    for i,k in [(1,'only_2020'),(2,'only_1996'),(3,'both')]:
        q=state==i;stats[k]={'pixels':int(q.sum()),'approx_km2':float((q.sum(axis=1)*row_area).sum())}
    return state,lat,lon,stats
def mapped_pixels(ar,m,year='both'):
    state,lat,lon,_=gmw_masks(ar,m);mask={'1996':np.isin(state,[2,3]),'2020':np.isin(state,[1,3]),'both':state==3,'difference':np.isin(state,[1,2]),'union':state>0}[year]
    i,j=np.where(mask)
    return pd.DataFrame(dict(name='GMW mapped mangrove class pixel',lat=lat[i],lon=lon[j],classification=state[i,j]))
def frame(o):return pd.DataFrame(o['rows'])
def exact_colocation(chl,kd,spm):
    frames=[]
    for obj,field in [(chl,'chlorophyll_mg_m3'),(kd,'kd490_m_inv'),(spm,'spm_mg_l')]:
        d=frame(obj);frames.append(d[['time','lat','lon','value']].rename(columns={'value':field}))
    return frames[0].merge(frames[1],on=['time','lat','lon'],validate='one_to_one').merge(frames[2],on=['time','lat','lon'],validate='one_to_one')
def e_fold(k):
    x=np.asarray(k,dtype=float);return np.divide(1.,x,out=np.full_like(x,np.nan),where=(x>0)&np.isfinite(x))
def chlorophyll_screen(o,date,ratio=2.,minimum=1.,minimum_samples=3):
    if not (np.isfinite(ratio) and np.isfinite(minimum) and ratio>0 and minimum>=0 and minimum_samples>=1):raise ValueError('Invalid screening settings')
    d=frame(o);now=d[d.time==date].copy();past=d[d.time<date].copy()
    b=past.groupby(['lat','lon']).value.agg(['median','count']).reset_index().rename(columns={'median':'baseline_median','count':'baseline_count'})
    x=now.merge(b,on=['lat','lon'],validate='one_to_one');x=x[(x.baseline_count>=minimum_samples)&(x.baseline_median>0)].copy()
    x['ratio_to_earlier_samples']=x.value/x.baseline_median;x['screened']=(x.ratio_to_earlier_samples>=ratio)&(x.value>=minimum)
    return x
def sensor_csv(raw):
    if len(raw)>5_000_000:raise ValueError('CSV too large')
    d=pd.read_csv(io.BytesIO(raw));cols=['time_utc','lat','lon','temperature_c','salinity_psu','ph','dissolved_oxygen_mg_l']
    if not set(cols).issubset(d.columns) or d.empty or len(d)>100000:raise ValueError('Required headers missing or invalid row count')
    d=d[cols].copy();d['time_utc']=pd.to_datetime(d.time_utc,utc=True,errors='raise')
    if d.time_utc.isna().any() or d.duplicated(['time_utc','lat','lon']).any():raise ValueError('Missing/duplicate time and coordinate')
    for k,(lo,hi) in {'lat':(-90,90),'lon':(-180,180),'temperature_c':(-3,50),'salinity_psu':(0,80),'ph':(0,14),'dissolved_oxygen_mg_l':(0,50)}.items():
        v=pd.to_numeric(d[k],errors='raise')
        if not np.isfinite(v).all() or (~v.between(lo,hi)).any():raise ValueError('Out of admissible input range: '+k)
        d[k]=v
    return d

"""Research calculations, no operational coastal hazard model."""
import math,io
import numpy as np,pandas as pd
from scipy.ndimage import label
def wave_power(h,t):
    h,t=np.asarray(h,float),np.asarray(t,float)
    if np.any(~np.isfinite(h)) or np.any(~np.isfinite(t)) or np.any(h<0) or np.any(t<=0):raise ValueError('Finite nonnegative Hs and positive period required')
    return 1025*9.80665**2*h*h*t/(64*np.pi)/1000 # kW/m, mean-period proxy
def alongshore(power,direction,yaw):
    theta=(np.asarray(direction,float)-yaw+180)%360-180
    p=np.asarray(power,float)
    if np.any(~np.isfinite(theta)) or np.any(~np.isfinite(p)) or np.any(p<0):raise ValueError('Invalid incidence or power')
    return np.where(np.abs(theta)<=90,p*np.sin(np.deg2rad(theta))*np.cos(np.deg2rad(theta)),np.nan)
def wave_frame(o):
    d=pd.DataFrame(o['rows']).dropna(subset=['wave_height','wave_period','wave_direction']).copy()
    d=d[d.wave_period>0].copy()
    d['power_kw_m']=wave_power(d.wave_height,d.wave_period)
    return d
def estuary(volume_m3,flow_m3_s,river_salinity,ocean_salinity,observed):
    v,q,r,s,c=map(float,(volume_m3,flow_m3_s,river_salinity,ocean_salinity,observed))
    if not all(map(math.isfinite,(v,q,r,s,c))) or v<=0 or q<=0 or not 0<=r<s or not r<=c<=s:raise ValueError('Invalid mixing/residence inputs')
    return dict(flushing_days=v/q/86400,freshwater_fraction=(s-c)/(s-r))
def sediment(q,c):
    q,c=np.asarray(q,float),np.asarray(c,float)
    if np.any(~np.isfinite(q)) or np.any(~np.isfinite(c)) or np.any(q<0) or np.any(c<0):raise ValueError('Discharge and concentration must be finite and nonnegative')
    return q*c*.0864 # t/day equivalent instant rate; not a daily integration
def sediment_csv(raw):
    if len(raw)>5_000_000:raise ValueError('CSV too large')
    d=pd.read_csv(io.BytesIO(raw));required=['time_utc','discharge_m3_s','ssc_mg_l']
    if not set(required).issubset(d.columns) or d.empty or len(d)>100000:raise ValueError('Required columns missing or invalid row count')
    d=d[required].copy();d['time_utc']=pd.to_datetime(d.time_utc,utc=True,errors='raise')
    if d.time_utc.isna().any() or d.time_utc.duplicated().any():raise ValueError('Missing or duplicate time')
    d['instantaneous_equivalent_t_day']=sediment(d.discharge_m3_s,d.ssc_mg_l)
    return d.sort_values('time_utc')
def ndwi(g,n,s,scale=.0001,offset=-.1,threshold=0):
    g,n=np.asarray(g,float)*scale+offset,np.asarray(n,float)*scale+offset;s=np.asarray(s)
    if g.shape!=n.shape or g.shape!=s.shape or g.ndim!=2:raise ValueError('Arrays must have identical 2D shape')
    valid=np.isin(s,[4,5,6])&np.isfinite(g)&np.isfinite(n)&(g>=0)&(n>=0)&((g+n)>1e-5)
    index=np.divide(g-n,g+n,out=np.full_like(g,np.nan),where=valid)
    return index,valid,valid&(index>threshold)
def seaward_boundary(water,valid):
    if water.shape!=valid.shape or water.ndim!=2:raise ValueError('Mask shape mismatch')
    labels,_=label(water&valid);sea=np.unique(labels[:,0]);sea=sea[sea>0];connected=np.isin(labels,sea);out=np.full(water.shape[0],-1,int)
    for i,row in enumerate(connected):
        if not row[0]:continue
        non=np.flatnonzero(~row)
        if not len(non):continue
        j=non[0]
        # skip cloud/missing and isolated speckle, require 3 consecutive known land pixels
        if j+3<=water.shape[1] and np.all(valid[i,j:j+3]&~water[i,j:j+3]):out[i]=j
    return out
def waterline_pair(a,meta,threshold=0,method="scl"):
    masks=[];bounds=[]
    for i,s in enumerate(meta['scenes']):
        idx,v,w=ndwi(a[f'green_{i}'],a[f'nir_{i}'],a[f'scl_{i}'],s['reflectance_scale'],s['reflectance_offset'],threshold)
        if method=='scl':
            v=np.isin(a[f'scl_{i}'],[4,5,6]);w=a[f'scl_{i}']==6
        elif method!='ndwi':raise ValueError('Unknown water classification method')
        masks.append((idx,v,w));bounds.append(seaward_boundary(w,v))
    rows=[]
    for i,(j,k) in enumerate(zip(*bounds)):
        if min(j,k)<0:continue
        rows.append(dict(row=i,lat=float(a['lat'][i,k]),lon=float(a['lon'][i,k]),lat_a=float(a['lat'][i,j]),lon_a=float(a['lon'][i,j]),lat_b=float(a['lat'][i,k]),lon_b=float(a['lon'][i,k]),x_a=float(a['x'][j]),x_b=float(a['x'][k]),eastward_m=float(a['x'][k]-a['x'][j]),name='Candidate waterline',date_a=meta['scenes'][0]['datetime'],date_b=meta['scenes'][1]['datetime']))
    return pd.DataFrame(rows),masks
def trend_classes(d,threshold=.5):
    if threshold<0:raise ValueError('Invalid threshold')
    return np.where(d.linearity!='StrongLin','Not strong linear',np.where(d.rate_m_year<-threshold,'Recessional',np.where(d.rate_m_year>threshold,'Depositional','Within threshold')))
def slope_grid(o):
    z=np.array(o['z']);y=np.array(o['lat']);x=np.array(o['lon'])
    dy=np.gradient(y)*111132;dx=np.gradient(x)[None,:]*111320*np.cos(np.deg2rad(y[:,None]))
    return np.degrees(np.arctan(np.hypot(np.gradient(z,axis=0)/dy[:,None],np.gradient(z,axis=1)/dx)))

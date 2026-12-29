"""Native-grid regional clipping, source-aware nearest marine sampling, archive filtering."""
from functools import lru_cache
import json,math
import numpy as np,pandas as pd
from . import providers as p,regions as r
FIELDS={
 'wind':('10 m wind speed','m/s','viridis',0,25,'atmos'),
 't2m':('2 m air temperature','°C','coolwarm',5,40,'atmos'),
 'mslp':('Mean sea-level pressure','hPa','viridis',985,1030,'atmos'),
 'rain':('Accumulated precipitation (water equivalent)','mm','YlGnBu',0,100,'atmos'),
 'hs':('Combined significant wave height','m','turbo',0,6,'wave'),
 'swell':('First swell partition height','m','turbo',0,5,'wave'),
 'period':('Primary wave mean period','s','plasma',0,20,'wave'),
 'sst':('Sea surface temperature','°C','turbo',18,33,'sst'),
 'anom':('SST anomaly vs 1971–2000','°C','RdBu_r',-4,4,'sst'),
 'current':('Merged surface current speed','m/s','viridis',0,1.5,'currents'),
}
@lru_cache(maxsize=1)
def geography():
 from shapely.geometry import shape
 from shapely.ops import unary_union
 a=json.loads((p.ARCH/'coastal_admin1.geojson').read_text())
 g={f['properties']['name']:shape(f['geometry']) for f in a['features']}
 g[r.ALL]=unary_union(list(g.values()))
 return g
def state_mask(y,x,region):
 from shapely import intersects_xy
 xx,yy=np.meshgrid(x,y)
 return intersects_xy(geography()[region],xx,yy)
def crop(o,v,region):
 w,e,s,n=r.bounds(region);y=np.asarray(o['lat'],float);x=np.asarray(o['lon'],float)
 iy=np.flatnonzero((y>=s)&(y<=n));ix=np.flatnonzero((x>=w)&(x<=e))
 return y[iy],x[ix],np.asarray(v,float)[np.ix_(iy,ix)]
def field(o,key,region,lead=24,current_time=None,land_only=False):
 """Return y,x,v,uv,valid; actual current cell positions preserved separately."""
 dataset=FIELDS[key][-1]
 if o['dataset']!=dataset:raise ValueError('Wrong snapshot dataset')
 uv=None
 if dataset in ('atmos','wave'):
  if lead not in p.LEADS:raise ValueError('Unknown lead')
  f=o['frames'][str(lead)];valid=f['valid']
  if key=='rain' and lead==0:raise ValueError('No f000 accumulated rainfall')
  if key=='wind':
   u=np.asarray(f['fields']['u10'],float);v=np.asarray(f['fields']['v10'],float);uv=(u,v);z=np.hypot(u,v)
  else:z=f['fields'][key]
 elif dataset=='sst':
  z=o['fields'][key];valid=o['valid_through']
 else:
  valid=current_time or sorted(o['frames'])[0];f=o['frames'][valid]
  u=np.asarray(f['u'],float);v=np.asarray(f['v'],float);uv=(u,v);z=np.hypot(u,v)
 y,x,z=crop(o,z,region)
 if uv is not None:uv=tuple(crop(o,v,region)[2] for v in uv)
 if land_only:
  if dataset!='atmos':raise ValueError('Land-only scope only for atmosphere')
  mask=state_mask(y,x,region);z=np.where(mask,z,np.nan)
  if uv is not None:uv=tuple(np.where(mask,v,np.nan) for v in uv)
 return y,x,z,uv,valid
def sample_table(o,key,region,lead=24,current_time=None,land_only=False):
 y,x,z,uv,valid=field(o,key,region,lead,current_time,land_only)
 xx,yy=np.meshgrid(x,y)
 if key=='current':
  centers=o['actual_provider_centers']
  for i,lat in enumerate(y):
   for j,lon in enumerate(x):
    pos=centers.get(f'{int(lat)},{int(lon)}')
    if pos:yy[i,j],xx[i,j]=pos
 d=pd.DataFrame({'latitude':yy.ravel(),'longitude':xx.ravel(),'value':z.ravel()})
 if key=='current':
  nx,ny=np.meshgrid(x,y);d['requested_latitude']=ny.ravel();d['requested_longitude']=nx.ravel()
 if uv is not None:
  d['east_m_s']=uv[0].ravel();d['north_m_s']=uv[1].ravel()
 d=d[np.isfinite(d.value)].reset_index(drop=True)
 d['field']=key;d['units']=FIELDS[key][1];d['valid_utc_or_day']=valid;d['provider']=o['dataset'];d['model_init_utc']=o.get('init_utc','')
 if key=='rain':d['accumulation_start_utc']=o['init_utc']
 return d
def distances(lat,lon,ys,xs):
 """Haversine distance in km."""
 y=np.radians(np.asarray(ys)-lat);x=np.radians(np.asarray(xs)-lon)
 a=np.sin(y/2)**2+np.cos(np.radians(lat))*np.cos(np.radians(ys))*np.sin(x/2)**2
 return 6371.0088*2*np.arcsin(np.sqrt(np.clip(a,0,1)))
def nearest(d,lat,lon,max_km):
 if d.empty:return None
 ds=distances(lat,lon,d.latitude.values,d.longitude.values);i=int(np.argmin(ds))
 if ds[i]>max_km:return None
 row=d.iloc[i].to_dict();row['distance_km']=float(ds[i]);return row
def site_table(snapshots,region,lead=24,current_time=None):
 out=[]
 for key in ('wind','t2m','mslp','rain','hs','sst','current'):
  if key=='rain' and lead==0:continue
  o=snapshots[FIELDS[key][-1]]
  d=sample_table(o,key,r.ALL,lead,current_time)
  valid=field(o,key,r.ALL,lead,current_time)[-1]
  for name,y,x in r.sites(region):
   near=nearest(d,y,x,160 if key=='current' else 100 if key in ('hs','sst') else 45)
   out.append({'site':name,'site_latitude':y,'site_longitude':x,'field':FIELDS[key][0],'value':None if near is None else near['value'],'units':FIELDS[key][1],'sample_latitude':None if near is None else near['latitude'],'sample_longitude':None if near is None else near['longitude'],'distance_km':None if near is None else near['distance_km'],'valid_utc_or_day':valid,'model_init_utc':o.get('init_utc',''),'status':'no valid nearby model cell' if near is None else 'model/analysis sample, not station data'})
 return pd.DataFrame(out)
def tracks(o,region,first=1980,last=2100):
 w,e,s,n=r.bounds(region);d=pd.DataFrame(o['rows'],columns=o['columns'])
 return d[d.season.between(first,last)&d.longitude.between(w,e)&d.latitude.between(s,n)].sort_values(['sid','utc']).reset_index(drop=True)
def summary(d):
 if d.empty:return {'samples':0,'mean':None,'max':None}
 # Current grid is irregular, so mean is a sample mean, never a spatial mean.
 return {'samples':len(d),'mean':float(d.value.mean()),'max':float(d.value.max())}

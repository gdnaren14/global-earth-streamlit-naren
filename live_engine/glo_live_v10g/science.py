"""Research-only processing; observations, model values and hypothetical scenarios remain distinct."""
from functools import lru_cache
import io,gzip,json,math
import numpy as np,pandas as pd
from pyproj import Geod,Transformer
from shapely.geometry import shape,Point
from shapely.ops import transform
from shapely.strtree import STRtree
from . import ARCH
from .io import verified,get
G=Geod(ellps='WGS84')
def archive(name):
 p=verified(ARCH/name)
 return json.loads(gzip.decompress(p.read_bytes()) if name.endswith('.gz') else p.read_bytes())
def dem():
 m=archive('imja_dem.json')
 with np.load(verified(ARCH/'imja_dem.npz'),allow_pickle=False) as f:z=f['elevation']
 if z.shape!=tuple(m['shape']) or not np.isfinite(z).all():raise ValueError('DSM invalid')
 return z,m
def rowcol(m,lon,lat):
 x,y=Transformer.from_crs(4326,m['crs'],always_xy=True).transform(lon,lat);a,b,c,d=m['bounds'];p=m['pixel_m']
 r=int(math.floor((d-y)/p));j=int(math.floor((x-a)/p))
 if not 0<=r<m['shape'][0] or not 0<=j<m['shape'][1]:raise ValueError('outside DSM')
 return r,j
def coords(m,cells):
 a,b,c,d=m['bounds'];p=m['pixel_m'];tr=Transformer.from_crs(m['crs'],4326,always_xy=True)
 return [tr.transform(a+(j+.5)*p,d-(i+.5)*p) for i,j in cells]
@lru_cache(maxsize=1)
def basin_shapes():
 f=archive('basins.geojson')['features'];return [(p['properties']['name'],shape(p['geometry'])) for p in f]
def basin_labels(lon,lat):
 p=Point(lon,lat);return [n for n,g in basin_shapes() if g.covers(p)]
def local_connectivity():
 from .routing import drainage,downstream,catchment
 z,m=dem();d=drainage(z,m['pixel_m'])
 ref=shape(archive('imja_reference.geojson')['features'][0]['geometry']);center=ref.representative_point()
 r,c=rowcol(m,center.x,center.y);mask,clipped=catchment(d,r,c)
 route=downstream(d,r,c)
 tr=Transformer.from_crs(4326,m['crs'],always_xy=True).transform;ref_m=transform(tr,ref);rows=[]
 for f in archive('rgi_local.geojson')['features']:
  g=shape(f['geometry']);p=g.representative_point()
  try:i,j=rowcol(m,p.x,p.y)
  except ValueError:continue
  path=downstream(d,i,j);ll=coords(m,path);cross=any(ref.covers(Point(x,y)) for x,y in ll)
  rows.append({'glacier_id':f['properties']['id'],'reference_date':f['properties']['source_date'],'longitude':p.x,'latitude':p.y,'distance_to_reference_m':transform(tr,g).distance(ref_m),'route_intersects_reference_cells':cross,'route_cells':len(path)})
 return pd.DataFrame(rows),z,m,d,mask,clipped,route
def storage(packets=None):
 rows=[]
 for p in packets if packets is not None else (get('swot') or {}).get('packets',[]):
  d=pd.DataFrame(p.get('rows',[]))
  cols=['time','wse','wse_u','area_total','area_tot_u','quality_f','partial_f','ice_clim_f','calidad']
  if d.empty or not set(cols)<=set(d):continue
  d['t']=pd.to_datetime(d.time,utc=True,errors='coerce',format='mixed')
  for k in cols[1:-1]:d[k]=pd.to_numeric(d[k],errors='coerce')
  valid=d.t.notna()&~d.duplicated('t',keep=False)&d.wse.between(-500,10000)&d.wse_u.between(0,.5)&d.area_total.between(1e-6,100000)&d.area_tot_u.between(0,100000)&(d.area_tot_u<=d.area_total)&d.quality_f.eq(0)&d.partial_f.eq(0)&d.ice_clim_f.eq(0)&d.calidad.eq('buena')
  q=d[valid].sort_values('t')
  for (_,a),(_,b) in zip(q.iloc[:-1].iterrows(),q.iloc[1:].iterrows()):
   h=b.wse-a.wse;hu=a.wse_u+b.wse_u;area=(a.area_total+b.area_total)/2;au=(a.area_tot_u+b.area_tot_u)/2
   bounds=[x*y*1e6 for x in (max(0,area-au),area+au) for y in (h-hu,h+hu)]
   rows.append({'pld_id':p['id'],'label':p.get('label'),'start_utc':a.t.isoformat(),'end_utc':b.t.isoformat(),'days':(b.t-a.t).total_seconds()/86400,'relative_storage_change_m3':area*h*1e6,'lower_bound_m3':min(bounds),'upper_bound_m3':max(bounds),'datum':p.get('vertical_datum'),'identity':'unverified provider segment; trapezoidal approximation'})
 return pd.DataFrame(rows)
SCHEMAS={
 'hydrograph':['timestamp_utc','discharge_m3_s','source_id','gauge_id'],
 'gauge':['timestamp_utc','station_id','latitude','longitude','water_level_m','discharge_m3_s','source_id','quality'],
 'riversp':['timestamp_utc','reach_id','discharge_estimate_m3_s','uncertainty_m3_s','quality','source_granule']}
def imported(buf,kind):
 if kind not in SCHEMAS or len(buf)>5_000_000:raise ValueError('schema or size')
 d=pd.read_csv(io.BytesIO(buf),dtype=str,keep_default_na=False)
 if list(d)!=SCHEMAS[kind] or not 1<=len(d)<=100000 or (d=='').any().any():raise ValueError('missing or incorrect fields')
 d['time']=pd.to_datetime(d.timestamp_utc,utc=True,errors='coerce',format='mixed')
 if d.time.isna().any() or not d.timestamp_utc.str.endswith(('Z','+00:00')).all():raise ValueError('UTC required')
 nums={'discharge_m3_s':(0,1e7),'discharge_estimate_m3_s':(0,1e7),'uncertainty_m3_s':(0,1e7),'water_level_m':(-1000,10000),'latitude':(-90,90),'longitude':(-180,180)}
 for k,(lo,hi) in nums.items():
  if k in d:
   d[k]=pd.to_numeric(d[k],errors='coerce')
   if not d[k].between(lo,hi).all():raise ValueError('invalid '+k)
 if 'quality' in d and not d.quality.isin(['good','suspect','unreviewed']).all():raise ValueError('quality must be good/suspect/unreviewed; map provider flags explicitly')
 group={'hydrograph':['source_id','gauge_id'],'gauge':['source_id','station_id'],'riversp':['reach_id']}[kind]
 if d.duplicated(group+['time']).any():raise ValueError('duplicate observations')
 d['provenance_status']='user-supplied; not independently verified'
 return d.sort_values(group+['time'])
def triangle(volume=100000,duration_min=120,peak_fraction=.35,steps=241):
 if not 0<volume<=1e9 or not 1<=duration_min<=1440 or not .05<=peak_fraction<=.95 or not 3<=steps<=2001:raise ValueError('scenario range')
 duration=duration_min*60;t=np.unique(np.r_[np.linspace(0,duration,steps),duration*peak_fraction]);peak=2*volume/duration
 q=np.where(t<=duration*peak_fraction,peak*t/(duration*peak_fraction),peak*(duration-t)/(duration*(1-peak_fraction)))
 return pd.DataFrame({'seconds':t,'discharge_m3_s':q})
def routed(volume=100000,duration_min=120,tau_min=30,reaches=3):
 if not 1<=tau_min<=600 or not 1<=reaches<=10:raise ValueError('scenario range')
 # Exact volume-preserving interval averages for triangular input, then discrete conservative reservoirs.
 h=triangle(volume,duration_min);dt=60.;n=int(duration_min+20*tau_min+1)
 t=np.arange(n+1)*dt;duration=duration_min*60;tp=.35*duration;peak=2*volume/duration
 def cumulative(s):
  s=np.clip(s,0,duration)
  return np.where(s<=tp,peak*s*s/(2*tp),volume-peak*(duration-s)**2/(2*(duration-tp)))
 q=np.diff(cumulative(t))/dt;out={'minute':t[1:]/60,'input_m3_s':q.copy()};fraction=1-np.exp(-dt/(tau_min*60));left=[]
 for j in range(reaches):
  s=0.;y=[]
  for a in q:s+=a*dt;release=s*fraction;s-=release;y.append(release/dt)
  q=np.array(y);out[f'out_{j+1}_m3_s']=q;left.append(s)
 return pd.DataFrame(out),{'input_m3':float(sum(out['input_m3_s'])*dt),'final_out_m3':float(sum(q)*dt),'remaining_storage_m3':float(sum(left))}
def manning(width=10,depth=1,slope=.005,n=.035):
 if not all(math.isfinite(v) and v>0 for v in (width,depth,slope,n)):raise ValueError('positive parameters')
 a=width*depth;r=a/(width+2*depth);q=a*r**(2/3)*slope**.5/n
 return {'area_m2':a,'hydraulic_radius_m':r,'uniform_flow_m3_s':q,'velocity_m_s':q/a}
def synthetic_connect(level=2.0):
 if not 0<=level<=10:raise ValueError('relative level')
 from scipy.ndimage import label
 y,x=np.mgrid[-50:51,-70:71];z=.06*abs(y)+.0007*(x-10)**2+2*np.exp(-((x-15)**2+(y-10)**2)/90)
 allowed=z<=level;labels,n=label(allowed);k=labels[50,70];mask=(labels==k) if k else np.zeros_like(allowed)
 return z,mask
def osm_proximity():
 f=archive('osm_features.geojson.gz')['features'];tr=Transformer.from_crs(4326,32645,always_xy=True).transform
 net=None
 from .network import network
 d=network()
 if d:
  from shapely.geometry import box
  region=box(86.75,27.80,86.98,27.97)
  net=[transform(tr,shape(a['geometry'])) for a in d['features'] if shape(a['geometry']).intersects(region)]
 if not net:return pd.DataFrame()
 tree=STRtree(net);rows=[]
 for a in f:
  p=a['properties'];g=shape(a['geometry'])
  if g.is_empty:continue
  gm=transform(tr,g);i=int(tree.nearest(gm));c=g.representative_point()
  rows.append({'osm_id':p['osm_id'],'name':p.get('name'),'kind':p.get('kind'),'longitude':c.x,'latitude':c.y,'nearest_mapped_reach_m':gm.distance(net[i])})
 return pd.DataFrame(rows).sort_values('nearest_mapped_reach_m')
def events():
 d=pd.read_csv(verified(ARCH/'glof_events.csv.gz'),low_memory=False);return d[d.longitude.between(67,105)&d.latitude.between(25,40)].copy()
def associations(radius_km=50,days=7):
 if not 1<=radius_km<=500 or not 0<=days<=90:raise ValueError('window')
 a=events();b=[]
 for x in (get('coolr') or {}).get('records',[]):b.append(('COOLR',x.get('objectid'),x.get('event_utc'),x.get('longitude'),x.get('latitude')))
 for x in (get('earthquakes') or {}).get('rows',[]):b.append(('USGS',x.get('id'),x.get('time'),x.get('longitude'),x.get('latitude')))
 d=pd.DataFrame(b,columns=['source','id','utc','longitude','latitude']);out=[]
 if d.empty:return pd.DataFrame()
 d['time']=pd.to_datetime(d.utc,utc=True,errors='coerce',format='mixed')
 d=d.dropna(subset=['time','longitude','latitude'])
 for _,r in a.iterrows():
  if not isinstance(r.date,str) or len(r.date)!=10:continue
  t=pd.to_datetime(r.date,utc=True,errors='coerce')
  if pd.isna(t):continue
  delta=(d.time.dt.normalize()-t).dt.days;v=d[delta.abs()<=days]
  if len(v):
   _,_,dist=G.inv(np.full(len(v),r.longitude),np.full(len(v),r.latitude),v.longitude.to_numpy(),v.latitude.to_numpy())
   for i,k in zip(v.index,dist):
    if k<=radius_km*1000:out.append({'glof_id':r.source_id,'glof_date':r.date,'other_source':v.loc[i,'source'],'other_id':v.loc[i,'id'],'other_date':v.loc[i,'utc'],'distance_km':k/1000,'calendar_day_difference':int(delta.loc[i]),'interpretation':'proximity only; no causation'})
 return pd.DataFrame(out,columns=['glof_id','glof_date','other_source','other_id','other_date','distance_km','calendar_day_difference','interpretation'])

"""Bounded local ATL06 reader. No external links, no automatic remote HDF5 access."""
import io,re
import h5py,numpy as np,pandas as pd
BEAMS=('gt1l','gt1r','gt2l','gt2r','gt3l','gt3r')
FIELDS=('latitude','longitude','h_li','h_li_sigma','atl06_quality_summary','segment_id','delta_time')
def read(data,max_sigma=2):
 if len(data)>50_000_000 or max_sigma<=0:raise ValueError('Input cap 50 MB; positive uncertainty threshold required')
 rows=[]
 with h5py.File(io.BytesIO(data),'r') as f:
  def safe(g,k):
   if not isinstance(g.get(k,getlink=True),h5py.HardLink):raise ValueError('Missing or nonlocal HDF5 link: '+k)
   return g[k]
  for beam in BEAMS:
   if beam not in f:continue
   group=safe(safe(f,beam),'land_ice_segments')
   a={}
   for k in FIELDS:
    ds=safe(group,k)
    if not isinstance(ds,h5py.Dataset) or ds.ndim!=1 or ds.size>2_000_000 or ds.is_virtual or ds.external or ds.dtype.kind not in 'iuf':raise ValueError('Unsupported dataset '+k)
    v=np.array(ds[:],dtype=np.float64);fill=ds.attrs.get('_FillValue')
    if fill is not None:v[v==float(fill)]=np.nan
    a[k]=v
   d=pd.DataFrame(a);valid=np.isfinite(d[list(FIELDS)]).all(axis=1)&d.latitude.between(-90,90)&d.longitude.between(-180,180)&d.h_li.between(-500,9000)&d.h_li_sigma.between(0,max_sigma,inclusive='right')&(d.atl06_quality_summary==0)&(d.segment_id>=0)&(d.delta_time>=0)
   d=d[valid].copy();d['beam']=beam;rows.append(d)
 if not rows:raise ValueError('No ATL06 land_ice_segments beams')
 return pd.concat(rows,ignore_index=True)
def track_id(name):
 m=re.search(r'ATL06_\d{14}_(\d{4})\d{4}_',name)
 return int(m.group(1)) if m else None
def compare(a,b,rgt_a,rgt_b,first,last,max_distance=30):
 if not rgt_a or rgt_a!=rgt_b or not 0<max_distance<=100:raise ValueError('Same known RGT and valid distance required')
 days=(pd.Timestamp(last)-pd.Timestamp(first)).total_seconds()/86400
 if days<=0:raise ValueError('Dates must increase')
 keys=['beam','segment_id'];a=a[~a.duplicated(keys,keep=False)];b=b[~b.duplicated(keys,keep=False)]
 x=a.merge(b,on=keys,suffixes=('_first','_last'),validate='one_to_one')
 lat1,lat2,lon1,lon2=[np.deg2rad(x[k].to_numpy()) for k in ('latitude_first','latitude_last','longitude_first','longitude_last')]
 hav=np.sin((lat2-lat1)/2)**2+np.cos(lat1)*np.cos(lat2)*np.sin((lon2-lon1)/2)**2
 dist=2*6371008.8*np.arcsin(np.sqrt(np.clip(hav,0,1)))
 x['distance_m']=dist;x=x[x.distance_m<=max_distance].copy()
 x['dh_m']=x.h_li_last-x.h_li_first;x['dh_m_per_year']=x.dh_m*365.2425/days
 x['sigma_combined_m']=np.hypot(x.h_li_sigma_first,x.h_li_sigma_last)
 return x

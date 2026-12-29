"""Verified reference inventory and published WGMS annual estimates."""
from functools import lru_cache
import hashlib,json
import pandas as pd
import numpy as np
from . import ARCH
REGIONS={'01':'Alaska','02':'Western Canada & USA','03':'Arctic Canada North','04':'Arctic Canada South','05':'Greenland Periphery','06':'Iceland','07':'Svalbard & Jan Mayen','08':'Scandinavia','09':'Russian Arctic','10':'North Asia','11':'Central Europe','12':'Caucasus & Middle East','13':'Central Asia','14':'South Asia West','15':'South Asia East','16':'Low Latitudes','17':'Southern Andes','18':'New Zealand','19':'Antarctic & Subantarctic'}
HMA=('13','14','15')
INDIA=['Ladakh','Jammu and Kashmir','Himachal Pradesh','Uttarakhand','Sikkim','Arunachal Pradesh','West Bengal','Assam','Nagaland','Manipur','Mizoram','Meghalaya','Tripura']
SPECIAL={'Pakistan-administered Kashmir (PoK)':('disputed_area',['Azad Kashmir','Gilgit-Baltistan']),
'China-administered disputed areas (CoK)':('disputed_area',['Aksai Chin','Shaksam Valley']),
'Tibet (Xizang)':('admin_region',['Tibet (Xizang)']),
'Siachen disputed / indeterminate':('admin_country',['Indeterminate (Siachen)'])}
COUNTRIES=['India','Pakistan','China','Nepal','Bhutan','Myanmar (Burma)','Bangladesh','Afghanistan','Kazakhstan','Kyrgyzstan','Tajikistan','Uzbekistan']
@lru_cache(maxsize=1)
def load():
 p=ARCH/'rgi7_global.csv.gz';m=json.loads((ARCH/'rgi7_global_metadata.json').read_text())
 if hashlib.sha256(p.read_bytes()).hexdigest()!=m['sha256']:raise ValueError('Inventory checksum mismatch')
 d=pd.read_csv(p,dtype={'o1region':str,'o2region':str},keep_default_na=False,na_values=['NaN'])
 if len(d)!=m['records'] or not d.rgi_id.is_unique or not np.isfinite(d[['cenlon','cenlat','area_km2']]).all().all() or not (d.area_km2>0).all():raise ValueError('Invalid inventory')
 return d,m
def select(d,regions=None,scope='All',province='All',area_min=0,area_max=None,query=''):
 if regions is not None:d=d[d.o1region.isin(regions)]
 if scope in SPECIAL:
  c,vs=SPECIAL[scope];d=d[d[c].isin(vs)]
 elif scope!='All':d=d[d.admin_country==scope]
 if province!='All':d=d[d.admin_region==province]
 d=d[d.area_km2>=area_min]
 if area_max is not None:d=d[d.area_km2<=area_max]
 q=query.strip()
 if q:
  d=d[d.rgi_id.str.contains(q,case=False,regex=False)|d.glims_id.str.contains(q,case=False,regex=False)|d.glac_name.str.contains(q,case=False,regex=False)]
 return d
def summary(d,col='o1region'):
 return d.groupby(col,dropna=False).agg(glaciers=('rgi_id','size'),area_km2=('area_km2','sum')).reset_index()
@lru_cache(maxsize=2)
def wgms(name):
 if name not in ('global','hma'):raise ValueError('Unknown WGMS packet')
 packet=json.loads((ARCH/f'wgms_{name}.json').read_text())
 raw=json.dumps(packet['payload'],sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
 if hashlib.sha256(raw).hexdigest()!=packet['sha256']:raise ValueError('WGMS archive checksum mismatch')
 return packet['payload']
def mass_series(region='Global'):
 p=wgms('global')
 return pd.DataFrame(p['global_series'] if region=='Global' else p['regions'][region])
def mass_grid(year,region=None):
 p=wgms('hma');d=pd.DataFrame(p['rows'][str(year)],columns=p['columns'])
 if region:
  w,s,e,n=region;d=d[d.longitude.between(w,e)&d.latitude.between(s,n)]
 return d
def nearby(d,lat,lon,radius_km):
 """Great-circle distance to inventory centroids (not outline distance)."""
 if not all(np.isfinite([lat,lon,radius_km])) or not -90<=lat<=90 or not -180<=lon<=180 or not 0<radius_km<=500:raise ValueError('Invalid coordinate/radius')
 la=np.deg2rad(lat);lb=np.deg2rad(d.cenlat.to_numpy(dtype=float));dl=np.deg2rad(d.cenlon.to_numpy(dtype=float)-lon)
 q=np.sin((lb-la)/2)**2+np.cos(la)*np.cos(lb)*np.sin(dl/2)**2
 dist=6371.0088*2*np.arcsin(np.sqrt(np.clip(q,0,1)))
 out=d.loc[dist<=radius_km].copy();out['centroid_distance_km']=dist[dist<=radius_km]
 return out.sort_values('centroid_distance_km')

"""Read the complete RGI7 G regional attribute inventory and filter without guessing names."""
from functools import lru_cache
import json,hashlib
import numpy as np,pandas as pd
from .events import ARCH
FILE=ARCH/'rgi7_asia_13_14_15.csv.gz';META=ARCH/'rgi_metadata.json'
REGIONS={'13':'Central Asia','14':'South Asia West','15':'South Asia East'}
COUNTRIES=['India','Pakistan','China','Nepal','Bhutan','Myanmar (Burma)','Bangladesh','Afghanistan','Kazakhstan','Kyrgyzstan','Tajikistan','Uzbekistan','Indeterminate (Siachen)','Unassigned']
INDIA=['Ladakh','Jammu and Kashmir','Himachal Pradesh','Uttarakhand','Sikkim','Arunachal Pradesh','West Bengal','Assam','Nagaland','Manipur','Mizoram','Meghalaya','Tripura']
SPECIAL={
 'Pakistan-administered Kashmir (PoK; Azad Kashmir and Gilgit-Baltistan)':('disputed_area',['Azad Kashmir','Gilgit-Baltistan']),
 'China-administered disputed areas (CoK; Aksai Chin and Shaksgam Valley)':('disputed_area',['Aksai Chin','Shaksam Valley']),
 'Siachen disputed/indeterminate area':('disputed_area',['Siachen Glacier']),
 'Tibet (Xizang)':('admin_region',['Tibet (Xizang)']),
}
@lru_cache(maxsize=1)
def load():
 m=json.loads(META.read_text())
 if hashlib.sha256(FILE.read_bytes()).hexdigest()!=m['inventory_sha256']:raise ValueError('Inventory checksum mismatch')
 d=pd.read_csv(FILE,dtype={'o1region':str,'o2region':str},keep_default_na=False,na_values=['NaN'])
 if len(d)!=m['records'] or not d.rgi_id.is_unique:raise ValueError('RGI inventory count or IDs inconsistent')
 return d,m
def select(d,scope='All inventory regions',rgi=None,province='All',min_area=0,max_area=None,search=''):
 if scope in SPECIAL:
  col,vals=SPECIAL[scope];d=d[d[col].isin(vals)]
 elif scope!='All inventory regions':
  d=d[d.admin_country==scope]
 if rgi:d=d[d.o1region.isin(rgi)]
 if province!='All':d=d[d.admin_region==province]
 d=d[d.area_km2>=min_area]
 if max_area is not None:d=d[d.area_km2<=max_area]
 q=search.strip()
 if q:d=d[d.rgi_id.str.contains(q,case=False,regex=False)|d.glims_id.str.contains(q,case=False,regex=False)|d.glac_name.str.contains(q,case=False,regex=False)]
 return d
def summary(d,col):
 return d.groupby(col,dropna=False).agg(glaciers=('rgi_id','size'),area_km2=('area_km2','sum')).reset_index()
def display_names(d):
 return d.glac_name.where(d.glac_name.astype(str).str.strip()!='','Unnamed (use RGI ID)')

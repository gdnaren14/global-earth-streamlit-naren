import json,hashlib,gzip
from pathlib import Path
from zipfile import ZipFile
import shapefile,pandas as pd,numpy as np
from shapely import make_valid,intersects_xy
from shapely.geometry import shape,box,mapping
from shapely.ops import unary_union
import argparse,requests
ap=argparse.ArgumentParser(description='Rebuild RGI 7.0 reference atlas using fixed-version inventory and Natural Earth polygons')
ap.add_argument('--input-dir',type=Path,default=Path('raw_eqg'));ap.add_argument('--fetch',action='store_true');ap.add_argument('--output-dir',type=Path,default=Path(__file__).resolve().parents[1]/'data/eqg_v10a/archive')
args=ap.parse_args();raw=args.input_dir;out=args.output_dir;out.mkdir(parents=True,exist_ok=True);raw.mkdir(parents=True,exist_ok=True)
if args.fetch:
 urls={'rgi.csv':'https://cluster.klima.uni-bremen.de/~oggm/rgi/RGI2000-v7.0-G-global-attributes.csv','ne_units.zip':'https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_map_units.zip','ne_disputed.zip':'https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_disputed_areas.zip','ne_admin1.zip':'https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_1_states_provinces.zip'}
 for name,u in urls.items():
  with requests.get(u,timeout=(12,120),stream=True) as response:
   response.raise_for_status();size=0
   with (raw/(name+'.tmp')).open('wb') as f:
    for b in response.iter_content(1024*1024):
     size+=len(b)
     if size>150_000_000:raise ValueError('Download size exceeds cap')
     f.write(b)
   (raw/(name+'.tmp')).replace(raw/name);(raw/(name+'.url')).write_text(u)

d=pd.read_csv(raw/'rgi.csv',dtype={'o1region':str,'o2region':str},low_memory=False)
d=d[d.o1region.isin(['13','14','15'])].copy().reset_index(drop=True)
assert len(d)==131762 and d.rgi_id.is_unique
cols=['rgi_id','glims_id','o1region','o2region','glac_name','src_date','cenlon','cenlat','area_km2','zmin_m','zmax_m','zmed_m','slope_deg','aspect_deg','lmax_m','surge_type','term_type','primeclass']
d=d[cols];x=d.cenlon.to_numpy();y=d.cenlat.to_numpy()
assert np.isfinite(x+y+d.area_km2).all() and (d.area_km2>0).all()
d['admin_country']='Unassigned';d['admin_region']='Unassigned';d['disputed_area']='';d['boundary_note']=''
bounds=box(65,25,105,47);features=[]
def records(name):
 with ZipFile(raw/(name+'.zip')) as z:
  n=next(n for n in z.namelist() if n.endswith('.shp'))
  r=shapefile.Reader(shp=z.open(n),shx=z.open(n[:-3]+'shx'),dbf=z.open(n[:-3]+'dbf'),encoding='utf8')
  for sr in r.iterShapeRecords():
   b=sr.shape.bbox
   if b[0]>105 or b[2]<65 or b[1]>47 or b[3]<25:continue
   g=make_valid(shape(sr.shape.__geo_interface__)).intersection(bounds)
   if g.is_empty:continue
   yield sr.record.as_dict(),g
def cover(g):
 a,b,c,e=g.bounds;ids=np.flatnonzero((x>=a)&(x<=c)&(y>=b)&(y<=e))
 return ids[intersects_xy(g,x[ids],y[ids])]
def feature(g,props):
 return dict(type='Feature',properties=props,geometry=mapping(g.simplify(.035,preserve_topology=True)))
# World map units use Natural Earth de-facto map interpretation. Leave uncertain unmatched.
for rec,g in records('ne_units'):
 ids=cover(g)
 name=rec['ADMIN'];name={'Myanmar':'Myanmar (Burma)','Siachen Glacier':'Indeterminate (Siachen)'}.get(name,name)
 if len(ids):d.loc[ids,'admin_country']=name
 features.append(feature(g,{'kind':'map_unit','name':name}))
# State/province tags only inside the matching administrative unit, not legal boundaries.
for rec,g in records('ne_admin1'):
 name=rec['name_en'] or rec['name'];name={'Xizang':'Tibet (Xizang)','Tibet':'Tibet (Xizang)'}.get(name,name)
 country={'Myanmar':'Myanmar (Burma)'}.get(rec['admin'],rec['admin'])
 ids=cover(g);ids=ids[d.loc[ids,'admin_country'].to_numpy()==country]
 if len(ids):d.loc[ids,'admin_region']=name
 if country in ('India','China','Pakistan','Nepal','Bhutan','Myanmar (Burma)','Bangladesh'):
  features.append(feature(g,{'kind':'admin1','name':name,'country':country}))
# Overlay explicit Natural Earth administrative/disputed-area labels, do not duplicate records.
for rec,g in records('ne_disputed'):
 ids=cover(g)
 if len(ids):
  d.loc[ids,'disputed_area']=rec['BRK_NAME'];d.loc[ids,'boundary_note']=rec['NOTE_BRK']
  if rec['TYPE']=='Indeterminate':
   d.loc[ids,'admin_country']='Indeterminate (Siachen)' if rec['BRK_NAME']=='Siachen Glacier' else 'Indeterminate'
   d.loc[ids,'admin_region']='Indeterminate'
  else:
   new={'Myanmar':'Myanmar (Burma)'}.get(rec['ADMIN'],rec['ADMIN'])
   changed=ids[d.loc[ids,'admin_country'].to_numpy()!=new];d.loc[changed,'admin_region']='Unassigned'
   d.loc[ids,'admin_country']=new
 features.append(feature(g,{'kind':'disputed','name':rec['BRK_NAME'],'note':rec['NOTE_BRK']}))
d['area_band']=pd.cut(d.area_km2,[0,.1,1,10,100,float('inf')],right=False,labels=['<0.1','0.1–<1','1–<10','10–<100','≥100']).astype(str)
# keep original source numeric precision rather than re-rounding boundary assignments
d.to_csv(out/'rgi7_asia_13_14_15.csv.gz',index=False,compression={'method':'gzip','compresslevel':6,'mtime':0})
(out/'regional_boundaries.geojson').write_text(json.dumps({'type':'FeatureCollection','features':features},ensure_ascii=False,separators=(',',':')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
sources={n:{'url':(raw/(n+'.url')).read_text(),'sha256':sha(raw/n)} for n in ['rgi.csv','ne_units.zip','ne_admin1.zip','ne_disputed.zip']}
from datetime import datetime,timezone
metadata=dict(dataset='RGI2000 v7.0 G regions 13, 14, 15',doi='10.5067/F6JMOVY5NAVZ',scope='Complete RGI7 first-order Central Asia, South Asia West and South Asia East glacier records. Broader High Mountain Asia, not exclusively Himalayan range.',records=len(d),sources=sources,processed_utc=datetime.now(timezone.utc).isoformat(),inventory_sha256=sha(out/'rgi7_asia_13_14_15.csv.gz'),geometry_sha256=sha(out/'regional_boundaries.geojson'),assignment='Center-point intersect with Natural Earth 1:10m default map units, admin1 and disputed areas (geometry used before simplifying for display). Not glacier outline area intersection or legal sovereignty. Unassigned retained. RGI date is outline source date; not current glacier condition.',counts_by_rgi=d.groupby('o1region').size().to_dict())
(out/'rgi_metadata.json').write_text(json.dumps(metadata,indent=2))
print('RGI counts:',metadata['counts_by_rgi'],flush=True);print(d.groupby('admin_country').agg(n=('rgi_id','count'),area=('area_km2','sum')).to_string(),flush=True)
print('IND states:',d[d.admin_country=='India'].groupby('admin_region').size().to_dict(),flush=True)
print('China:',d[d.admin_country=='China'].groupby('admin_region').size().to_dict(),flush=True)
print('Disputed:',d[d.disputed_area!=''].groupby(['admin_country','disputed_area']).size().to_string(),flush=True)
print('Bands:',d.area_band.value_counts().to_dict(),flush=True)
print('Size', (out/'rgi7_asia_13_14_15.csv.gz').stat().st_size,flush=True)

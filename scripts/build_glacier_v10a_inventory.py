"""Reproducible reference inventory builder; reads the RGI source and prior HMA atlas."""
import argparse,hashlib,json,sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10a import ARCH
p=argparse.ArgumentParser()
p.add_argument('--source',type=Path,required=True,help='RGI2000-v7.0-G-global-attributes.csv')
p.add_argument('--hma',type=Path,required=True,help='EQG V1.0A rgi7_asia_13_14_15.csv.gz')
p.add_argument('--hma-metadata',type=Path,required=True)
a=p.parse_args()
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
meta=json.loads(a.hma_metadata.read_text())
if sha(a.source)!=meta['sources']['rgi.csv']['sha256'] or sha(a.hma)!=meta['inventory_sha256']:raise ValueError('Source differs from verified RGI7/EQG baseline; review new release explicitly.')
cols=['rgi_id','glims_id','o1region','o2region','glac_name','src_date','cenlon','cenlat','area_km2','zmin_m','zmax_m','zmed_m','slope_deg','lmax_m']
global_df=pd.read_csv(a.source,usecols=cols,dtype={'o1region':str,'o2region':str},low_memory=False)
tags=['rgi_id','admin_country','admin_region','disputed_area']
h=pd.read_csv(a.hma,usecols=tags,keep_default_na=False)
assert len(global_df)==274531 and global_df.rgi_id.is_unique and len(h)==131762 and h.rgi_id.is_unique
assert set(global_df[global_df.o1region.isin(['13','14','15'])].rgi_id)==set(h.rgi_id)
d=global_df.merge(h,how='left',on='rgi_id',validate='one_to_one')
ARCH.mkdir(parents=True,exist_ok=True)
file=ARCH/'rgi7_global.csv.gz'
d.to_csv(file,index=False,compression={'method':'gzip','compresslevel':6,'mtime':0})
m={'dataset':'RGI2000 v7.0 G global glacier attribute inventory (centroids, not outlines)','doi':'10.5067/F6JMOVY5NAVZ','source':meta['sources']['rgi.csv'],'hma_source':meta,'records':len(d),'sha256':sha(file),'counts':d.groupby('o1region').size().to_dict(),'tag_scope':'HMA RGI regions 13,14,15 only; existing Natural Earth centroid labels, no legal sovereignty or boundary-area inference.'}
(ARCH/'rgi7_global_metadata.json').write_text(json.dumps(m,indent=2))
print('Records',len(d),'size',file.stat().st_size,'counts',m['counts'],flush=True)
print('HMA labels',d[d.o1region.isin(['13','14','15'])].groupby('admin_country').size().to_dict(),flush=True)

"""Rank full-window candidates by valid historical shoreline SCL coverage, not estimated water area."""
import sys,json,concurrent.futures
from pathlib import Path
from shapely.geometry import shape,box
import numpy as np
raw=Path(sys.argv[1]);out=Path(sys.argv[2]);sys.argv=[sys.argv[0],'--raw',str(raw),'--output',str(out),'--kind','optical']
import acquire_glacier_v10c as ac
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10c.imagery import masks
b,x,y=ac.grid(ac.ROI,20);m={'bounds':b,'shape':[len(y),len(x)],'crs':ac.CRS};ref,_=masks(m)
tasks=[]
for year in (2017,2025,2026):
 d=json.loads((raw/f's2_{year}.json').read_text());fs=[f for f in d['features'] if shape(f['geometry']).covers(box(*ac.ROI)) and f['properties'].get('proj:epsg')==32645]
 # Limit screening to five best October/early November cloud-cover candidates plus prior initial full-scene choice.
 prior=min(fs,key=lambda x:x['properties']['eo:cloud_cover'])
 octs=[f for f in fs if f['properties']['datetime'][5:10]<='11-07'];fs=sorted(octs,key=lambda x:x['properties']['eo:cloud_cover'])[:5]
 if prior['id'] not in [f['id'] for f in fs]:fs.append(prior)
 tasks.extend([(year,f) for f in fs])
def one(item):
 yid,scene=item
 try:
  p=raw/(scene['id']+'_scl.npy')
  if p.exists():a=np.load(p,allow_pickle=False)
  else:a=ac.band(scene,'scl',x,y);np.save(p,a)
  return {'year':yid,'id':scene['id'],'scl_valid_fraction':float(np.isin(a[ref],[4,5,6]).mean()),'cloud_pct':scene['properties']['eo:cloud_cover']}
 except Exception as e:return {'year':yid,'id':scene['id'],'error':type(e).__name__}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:rows=list(ex.map(one,tasks))
selected={}
for yid in (2017,2025,2026):
 v=[r for r in rows if r['year']==yid and 'scl_valid_fraction' in r and r['id'].split('_')[2][4:]<='1107'];selected[str(yid)]=max(v,key=lambda r:(r['scl_valid_fraction'],-r['cloud_pct']))['id']
print(rows,selected,flush=True);(raw/'scl_selection.json').write_text(json.dumps({'selected':selected,'candidates':rows,'definition':'SCL valid fraction within the 2017 reference polygon; excludes snow/ice and shadows; not selected by estimated water area; final selection limited to October 1–November 7'},indent=2))

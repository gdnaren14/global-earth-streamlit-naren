import sys,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10a import catalog,ARCH,LATEST
p=argparse.ArgumentParser();p.add_argument('--archive',action='store_true');p.add_argument('--limit',type=int,default=8);a=p.parse_args()
d=catalog.refresh(catalog.load(),a.limit)
catalog.save(d,(ARCH if a.archive else LATEST)/'catalogue.json')
for x in d['packets']:print(x['region'],x['source'],x['status'],len(x['rows']),x.get('error',''),flush=True)
print('Checked',d['checked'],'hits',sum(len(p['rows']) for p in d['packets']),flush=True)

import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10e import DATA
from live_engine.eqsat_v10e import catalog as c
p=argparse.ArgumentParser();p.add_argument('--days',type=int,default=30);p.add_argument('--include-all-editions',action='store_true');p.add_argument('--archive',action='store_true');a=p.parse_args()
d=c.refresh(previous=c.local(),days=a.days,sources=list(c.SOURCES) if a.include_all_editions else c.DEFAULT_SOURCES)
c.save(d,DATA/('archive' if a.archive else 'latest')/'catalogue.json')
for p in d['packets']:print(p['region_id'],p['source'],p['status'],len(p['rows']),p.get('error',''))
print('CMR editions',d['editions']['status'],len(d['editions']['rows']),'USGS',d['events']['status'],len(d['events']['rows']))

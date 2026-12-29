import sys,argparse,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10e import catalog,downloads
p=argparse.ArgumentParser();p.add_argument('--id',action='append',required=True);p.add_argument('--output',default='local_satellite_products');p.add_argument('--max-bytes',type=int,default=2_000_000_000);p.add_argument('--execute',action='store_true');a=p.parse_args()
d=catalog.local()
if d is None:raise SystemExit('No validated catalogue snapshot')
r=downloads.plan(d,a.id);print(json.dumps(r,indent=2))
if a.execute:
    try:print(json.dumps(downloads.execute(r,a.output,a.max_bytes,True),indent=2))
    except Exception as e:raise SystemExit('Download stopped: '+type(e).__name__+'; verify access, disk and byte cap. Completed files remain local.')
else:print('DRY RUN — no authentication or data transfer. Use --execute only after reviewing the plan.')

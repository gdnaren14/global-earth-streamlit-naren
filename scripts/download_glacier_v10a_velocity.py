"""Local public asset download; explicit ID and --execute, bounded transfer."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10a import catalog,velocity
p=argparse.ArgumentParser();p.add_argument('--id',required=True);p.add_argument('--output',type=Path,default=Path('local_glacier_products'));p.add_argument('--max-bytes',type=int,default=20_000_000);p.add_argument('--execute',action='store_true');a=p.parse_args()
d=catalog.load()
rows=[r for q in (d or {}).get('packets',[]) if q['source']=='ITS_LIVE velocity' for r in q['rows'] if r['id']==a.id]
if not rows:raise SystemExit('Select an exact catalogue ID from page 718')
r=rows[0];print(r['id'],r['link'])
if a.execute:print(velocity.download(r,a.output,a.max_bytes))
else:print('Dry run only; no download')

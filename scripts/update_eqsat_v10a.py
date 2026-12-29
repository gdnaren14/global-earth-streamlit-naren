"""Collect real seismic reports and regional satellite discovery metadata."""
from pathlib import Path
import sys,argparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10a import ground as g,catalogue as c,kml
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--archive',action='store_true',help='Create a fixed bundled provider snapshot');ap.add_argument('--export-only',action='store_true');args=ap.parse_args()
 old,_=c.load_local()
 if args.export_only:
  if old is None:raise SystemExit('No validated snapshot to export')
  kml.export(old);return
 at=g.now()
 def update(key):
  try:
   d=g.fetch(key);prior,_=g.load(key)
   if prior and prior.get('provider_generated_utc') and d.get('provider_generated_utc') and g.parse_time(d['provider_generated_utc'])<g.parse_time(prior['provider_generated_utc']):raise ValueError('Provider timestamp rollback')
   g.save(key,d,(g.ARCH if args.archive else g.LATEST)/(key+'.json'))
   print(key,'fetched',len(d['events']),d['retrieved_utc'],flush=True)
   return key,d
  except Exception as exc:
   d,mode=g.load(key);print(key,'retained' if d else 'unavailable',type(exc).__name__,str(exc)[:100],flush=True);return key,d
 with ThreadPoolExecutor(3) as pool:packets=dict(pool.map(update,g.TTL))
 areas=c.build_areas(packets,at)
 d=c.refresh(areas,at,old)
 for p in d['packets']:print(p['region_id'],p['source'],p['status'],len(p['rows']),p['error'] or '',flush=True)
 if not any(p['status']=='fetched' for p in d['packets']):raise SystemExit('All satellite providers failed; preserve previous published catalogue.')
 c.save(d,c.ARCH if args.archive else c.LATEST);kml.export(d)
 print('Published',len(d['areas']),'study areas',len(d['packets']),'source-region requests',flush=True)
if __name__=='__main__':main()

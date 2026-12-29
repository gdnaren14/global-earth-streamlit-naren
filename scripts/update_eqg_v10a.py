import argparse,sys,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqg_v10a import events as e,kml
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--export-only',action='store_true');ap.add_argument('--glaciers',action='store_true');args=ap.parse_args()
 if not args.export_only:
  def update(key):
   try:
    new=e.fetch(key);old,_=e.load(key)
    if old and new.get('provider_generated_utc') and old.get('provider_generated_utc') and e.parse_time(new['provider_generated_utc'])<e.parse_time(old['provider_generated_utc']):raise ValueError('Provider rollback')
    e.save(key,new);return key,{'status':'fetched','retrieved_utc':new['retrieved_utc'],'rows':len(new['events'])}
   except Exception as x:return key,{'status':'retained previous snapshot if available','error':type(x).__name__+': '+str(x)[:180]}
  with ThreadPoolExecutor(3) as pool:status=dict(pool.map(update,e.TTL))
  e.atomic(e.DATA/'refresh_status.json',json.dumps({'checked_utc':e.iso(e.now()),'sources':status},indent=2).encode());print(status,flush=True)
 kml.update_quakes()
 if args.glaciers:kml.update_glaciers()

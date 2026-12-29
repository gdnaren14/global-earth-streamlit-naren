from pathlib import Path
import sys,json,os,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10s import providers as p,exports
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--export-only',action='store_true');args=ap.parse_args()
 if not args.export_only:
  status=p.refresh(os.getenv('OPEN_METEO_ENABLED','').lower()=='true')
  p.DATA.mkdir(parents=True,exist_ok=True);(p.DATA/'refresh_status.json').write_text(json.dumps({'checked_utc':p.now(),'providers':status},indent=2));print(status,flush=True)
 print(exports.generate(),flush=True)

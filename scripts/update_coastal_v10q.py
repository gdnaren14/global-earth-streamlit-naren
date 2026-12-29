from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10q import providers as p,exports
if __name__=='__main__':
    result=p.refresh();p.DATA.mkdir(parents=True,exist_ok=True)
    p.save(p.DATA/'refresh_status_checked.json',dict(checked_utc=p.now(),providers=result))
    (p.DATA/'refresh_status.json').write_text(json.dumps(dict(checked_utc=p.now(),providers=result),indent=2))
    print(json.dumps(result,indent=2));print(exports.generate())

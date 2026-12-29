"""Refresh a small regional NASA GIBS snapshot; preserve prior data on failure."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datetime import datetime,timedelta,timezone
import json,hashlib
from live_engine.coastal_v10b import engine as e
def main():
    d=e.DATA/"latest";d.mkdir(exist_ok=True)
    p=d/"manifest.json";m=json.loads(p.read_text()) if p.exists() else {}
    day=(datetime.now(timezone.utc).date()-timedelta(days=2)).isoformat()
    ext=e.REGIONS["India & northern Indian Ocean"];success=0
    for kind in e.LAYERS:
        try:
            b,url=e.wms(kind,day,ext)
            entry=dict(date=day,extent=list(ext),source=url,sha256=hashlib.sha256(b).hexdigest(),product=e.LAYERS[kind])
            if m.get(kind)!=entry or not (d/f"{kind}.png").exists():
                (d/f"{kind}.tmp").write_bytes(b);(d/f"{kind}.tmp").replace(d/f"{kind}.png");m[kind]=entry
            success+=1;print(kind,day,"OK")
        except Exception as exc:print(kind,"FAILED (previous snapshot retained)",exc)
    temp=d/"manifest.tmp";temp.write_text(json.dumps(m,indent=2)+"\n");temp.replace(p)
    if success==0:raise SystemExit(1)
if __name__=="__main__":main()

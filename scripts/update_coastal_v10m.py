"""Provider refresh. Historical OBIS cutoff is fixed intentionally; no individual observations."""
import argparse,sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10m import providers as p,exports
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--reef-only',action='store_true');ap.add_argument('--historical-only',action='store_true');ap.add_argument('--export-only',action='store_true');q=ap.parse_args()
    tasks=[]
    if not q.export_only:
        if not q.historical_only:tasks.append(('reef_stations',p.refresh_reef))
        if not q.reef_only:
            tasks.extend([('mpa_coverage',p.refresh_mpa),*[(f'obis_{k}',lambda k=k:p.refresh_grid(k)) for k in p.GRID_KEYS],('turtle_decades',p.refresh_turtle_years)])
    results={}
    for k,fn in tasks:
        try:o=fn();results[k]={'status':'success','valid_through':o['valid_through']}
        except Exception as ex:results[k]={'status':'failed','error':str(ex)[:500]}
        print(k,results[k],flush=True)
    if tasks:p.save(p.DATA/'latest'/'refresh_status.json',dict(kind='Refresh attempt',valid_through=datetime.now(timezone.utc).isoformat(),results=results,sources=[]))
    for x in exports.generate():print(*x,flush=True)
    return int(bool(tasks) and all(v['status']=='failed' for v in results.values()))
if __name__=='__main__':raise SystemExit(main())

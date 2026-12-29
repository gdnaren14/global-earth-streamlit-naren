"""Refresh three reef snapshots and two NOAA-20 chlorophyll regions independently."""
from pathlib import Path
import sys,concurrent.futures,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10j import providers as p
from build_coastal_v10j_kmz import build
def update():
    tasks={'reef_stations':p.refresh_reef,
           'reef_lakshadweep':lambda:p.refresh_timeline('Lakshadweep, India','https://coralreefwatch.noaa.gov/product/vs/data/lakshadweep.txt'),
           'reef_maldives':lambda:p.refresh_timeline('Maldives','https://coralreefwatch.noaa.gov/product/vs/data/maldives.txt')}
    status={}
    try:
        raw=p.download(p.RECENT_INFO,1_000_000);p.recent_date(raw)
        tasks.update({f'chl_recent_{r}':lambda r=r:p.refresh_chl(r,raw) for r in ['global','karnataka']})
    except Exception as exc:status['chl_recent_metadata']={'state':'failed; previous retained','error':str(exc)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        results={k:ex.submit(fn) for k,fn in tasks.items()}
        for k,f in results.items():
            try:o=f.result();status[k]={'state':'success','data_date':o['valid_through'],'rows':len(o['rows'])}
            except Exception as exc:status[k]={'state':'failed; previous retained','error':str(exc)}
    p.save(p.DATA/'latest/refresh_status.json',dict(retrieved_utc=p.utcnow().isoformat(),sources=status))
    print(json.dumps(status,indent=2));build()
    # Publish successful sources independently, but clearly mark all failures.
    if not any(v['state']=='success' for v in status.values()):raise RuntimeError('No provider refreshed')
    return status
if __name__=='__main__':update()

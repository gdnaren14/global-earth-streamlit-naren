"""Refresh public catalogues independently and preserve the last verified snapshot."""
from pathlib import Path
import sys,argparse,concurrent.futures,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10k import providers as p
from build_coastal_v10k_kmz import build
def update(micro=True,sar=True):
    tasks={}
    if micro:tasks['microplastics']=p.refresh_micro
    if sar:tasks['sar_catalogue']=p.refresh_sar
    if not tasks:raise ValueError('No sources selected')
    try:previous,_=p.load('refresh_status');status=previous.get('sources',{})
    except FileNotFoundError:status={}
    outcomes={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        fs={k:ex.submit(fn) for k,fn in tasks.items()}
        for k,f in fs.items():
            try:
                o=f.result();outcomes[k]={'state':'success','data_date':o['valid_through'],'rows':len(o['rows']),'attempt_utc':p.now().isoformat()}
            except Exception as exc:outcomes[k]={'state':'failed; previous retained','error':str(exc),'attempt_utc':p.now().isoformat()}
    status.update(outcomes);p.atomic(p.DATA/'latest/refresh_status.json',{'retrieved_utc':p.now().isoformat(),'sources':status})
    print(json.dumps(outcomes,indent=2),flush=True);build()
    # Status file is always published by workflow even on total provider failure.
    return outcomes
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--sar-only',action='store_true');a.add_argument('--micro-only',action='store_true');x=a.parse_args()
    if x.sar_only and x.micro_only:a.error('Choose only one source, or neither for both')
    status=update(not x.sar_only,not x.micro_only)
    if not any(s['state']=='success' for s in status.values()):raise SystemExit(1)

"""Independent sources refreshed on failure-safe schedule; exact snapshots retained."""
import argparse,sys,json
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10l import providers as p,exports
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--annual-only',action='store_true');parser.add_argument('--ocean-only',action='store_true');parser.add_argument('--export-only',action='store_true');q=parser.parse_args()
    tasks=[]
    if not q.export_only:
        if not q.ocean_only:tasks.extend([('capture',lambda:p.refresh_wb('capture')),('aquaculture',lambda:p.refresh_wb('aquaculture'))])
        if not q.annual_only:tasks.extend([('sst',p.refresh_sst),('chl_global',lambda:p.refresh_chl('global')),('chl_karnataka',lambda:p.refresh_chl('karnataka'))])
    status={}
    for k,fn in tasks:
        try:o=fn();status[k]={'status':'success','valid_through':o['valid_through']}
        except Exception as exc:status[k]={'status':'failed','error':str(exc)[:500]}
        print(k,status[k],flush=True)
    if tasks:p.save(p.DATA/'latest'/'refresh_status.json',{'kind':'Refresh attempt status','valid_through':datetime.now(timezone.utc).isoformat(),'sources':[],'results':status})
    for x in exports.generate():print(*x,flush=True)
    return int(bool(tasks) and all(q['status']=='failed' for q in status.values()))
if __name__=='__main__':raise SystemExit(main())

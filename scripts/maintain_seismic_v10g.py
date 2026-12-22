"""Run on authorized gateway host; stop collector/publisher/gateway before maintenance."""
import argparse,json,os
from live_engine.seismic_v10g.archive import audit,backup,restore,preview,prune
from live_engine.seismic_v10g.evidence import stamp

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("audit","backup","restore","preview","prune"))
    p.add_argument("--db",required=True,help="Existing source database")
    p.add_argument("--out",help="New backup or restored database (never overwrites)")
    p.add_argument("--cutoff-utc",help="Receipt time cutoff with explicit zone")
    p.add_argument("--apply",action="store_true",help="Explicitly apply pruning; requires a fresh verified backup")
    a=p.parse_args()
    os.umask(0o077)
    if a.action in ("backup","restore","prune") and not a.out:p.error("--out is required")
    if a.action in ("preview","prune") and not a.cutoff_utc:p.error("--cutoff-utc is required")
    if a.action=="audit":r=audit(a.db)
    elif a.action=="backup":r=backup(a.db,a.out)
    elif a.action=="restore":r=restore(a.db,a.out)
    elif a.action=="preview":r=preview(a.db,stamp(a.cutoff_utc))
    else:
        if not a.apply:p.error("Use preview first; prune requires --apply")
        r=prune(a.db,stamp(a.cutoff_utc),a.out,True)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()

"""Offline-first geophysics archive acquisition, validation and exports."""
import argparse,json
from pathlib import Path
from .geophys_store import refresh,manifest,get
from .geophys_catalog import CATALOG
from .geophys_export import build
ROOT=Path(__file__).resolve().parents[1]

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    r=sub.add_parser("refresh");r.add_argument("--output",default=str(ROOT/"data/geophys/live"))
    r.add_argument("--layer",nargs="+",choices=["all",*CATALOG],default=["all"])
    r.add_argument("--allow-partial",action="store_true",help="Explicitly allow partial acquisition; report all failures")
    e=sub.add_parser("export");e.add_argument("--output",default=str(ROOT/"data/geophys/live"))
    e.add_argument("--dest",default=str(ROOT/"google_earth/geophys_live"));e.add_argument("--preview",default=str(ROOT/"frontend/geophys_live"))
    e.add_argument("--base-url");e.add_argument("--no-models",action="store_true")
    v=sub.add_parser("verify");v.add_argument("--output",default=str(ROOT/"data/geophys/archived"))
    args=p.parse_args(argv)
    if args.cmd=="refresh":
        keys=list(CATALOG) if "all" in args.layer else args.layer
        result=refresh(args.output,keys);print(json.dumps(result,indent=2))
        failed=sum(x["status"]!="ok" for x in result.values())
        return 1 if failed and (not args.allow_partial or failed==len(result)) else 0
    if args.cmd=="export":
        print(json.dumps(build(args.output,args.dest,args.preview,args.base_url,not args.no_models),indent=2));return 0
    for k in manifest(args.output)["products"]:
        d,m=get(args.output,k);print(k,d.count,d.valid_time,m["sha256"])
    return 0
if __name__=="__main__":raise SystemExit(main())

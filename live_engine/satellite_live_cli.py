"""Explicit local updater, status and KML/KMZ export. No automatic publishing."""
import argparse, json, os, tempfile
from datetime import datetime, timezone
from pathlib import Path
from . import satellite_live_catalog as cat
from . import satellite_live_orbit as orb
from .satellite_live_export import kml, kmz, network_link

def write(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("wb",dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:f.write(data);f.flush();os.fsync(f.fileno())
        except Exception:tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
    print(path)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,default=cat.cache_dir())
    s=p.add_subparsers(dest="command",required=True)
    f=s.add_parser("refresh");f.add_argument("--group",choices=cat.GROUPS,required=True)
    s.add_parser("status")
    f=s.add_parser("resume-provider");f.add_argument("--investigated",action="store_true",required=True)
    f=s.add_parser("export");f.add_argument("--group",choices=cat.GROUPS,required=True);f.add_argument("--id",type=int,required=True)
    for f in [f,s.add_parser("historical-iss")]:
        f.add_argument("--start");f.add_argument("--minutes",type=int,default=100);f.add_argument("--step",type=int,default=120);f.add_argument("--out",type=Path,required=True)
    f=s.add_parser("network-link");f.add_argument("--url",required=True);f.add_argument("--out",type=Path,required=True)
    args=p.parse_args(argv)
    try:
        if args.command=="refresh":
            d=cat.refresh(args.cache,args.group);print(d["refresh_status"],d["retrieved_utc"],len(d["rows"]),"records")
        elif args.command=="status":print(json.dumps(cat.state(args.cache),indent=2))
        elif args.command=="resume-provider":cat.resume_provider(args.cache);print("Provider resumed; per-group two-hour limits still apply")
        elif args.command=="network-link":write(args.out,network_link(args.url))
        else:
            if args.command=="historical-iss":
                obj,ts=orb.from_tle(orb.SAMPLE_LINE1,orb.SAMPLE_LINE2,orb.SAMPLE_NAME)
                source,kind,start=orb.SAMPLE_SOURCE,"historical_sample",args.start or orb.SAMPLE_TIME
            else:
                d=cat.read_cache(args.cache,args.group);row=next((r for r in d["rows"] if int(r["NORAD_CAT_ID"])==args.id),None)
                if row is None:raise ValueError("Satellite not present in cached group")
                obj,ts=orb.from_omm(row);source,kind,start=d["source_url"],"provider_model",args.start or datetime.now(timezone.utc).isoformat()
            result=orb.propagate(obj,ts,start,args.minutes,args.step,source,kind)
            ext=args.out.suffix.lower()
            if ext not in {".kml",".kmz"}:raise ValueError("Output must end in .kml or .kmz")
            write(args.out,kmz(result) if ext==".kmz" else kml(result))
    except (ValueError,RuntimeError,OSError,KeyError) as e:p.exit(1,f"Error: {e}\n")

if __name__=="__main__":main()

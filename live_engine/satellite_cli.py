"""Local/scheduled image refresh. Never replaces archived images on acquisition failure."""
import argparse,json,sys
from datetime import datetime,timezone,timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from .satellite_catalog import PRODUCTS,WMTS
from .satellite_gibs import CAPS_URL,fetch_bytes,catalogue,merge_wmts_times,acquire
from .satellite_store import put,index,get
from .satellite_kml import kmz,network_links
from ._core.store import atomic_bytes
ROOT=Path(__file__).resolve().parents[1]
def refresh(args):
    root=Path(args.output)
    caps=Path(args.wms_xml).read_bytes() if args.wms_xml else fetch_bytes(CAPS_URL)
    items=catalogue(caps)
    try:
        wmts=Path(args.wmts_xml).read_bytes() if args.wmts_xml else fetch_bytes(WMTS)
        merge_wmts_times(items,wmts)
    except Exception as e:
        print(f"WMTS time catalogue unavailable: {e}",file=sys.stderr)
    keys=list(PRODUCTS) if args.layer==["all"] else args.layer
    atomic_bytes(root/"catalogue.json",json.dumps({"source":CAPS_URL,"wmts":WMTS,"items":items},indent=2).encode())
    if args.exact and len(keys)!=1:raise ValueError("--exact requires one layer")
    report={}
    def one(key):return acquire(PRODUCTS[key],items.get(PRODUCTS[key].layer),args.as_of,args.exact,args.width)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs={pool.submit(one,key):key for key in keys}
        # Only coordinator writes: no concurrent index update.
        for future in as_completed(jobs):
            key=jobs[future]
            try:
                raw,meta=future.result();put(root,raw,meta)
                report[key]={"status":"acquired","requested_time":meta["requested_time"],"time_status":meta["time_status"],"alpha_fraction":meta["opaque_or_partial_alpha_fraction"]}
            except Exception as e:report[key]={"status":"failed","error":str(e)}
            print(key,json.dumps(report[key]),flush=True)
    atomic_bytes(root/"last_refresh.json",json.dumps(report,indent=2).encode())
    return 1 if any(x["status"]=="failed" for x in report.values()) else 0
def export(args):
    root=Path(args.output);dest=Path(args.dest)
    keys=[]
    for key,dates in index(root)["products"].items():
        if not dates:continue
        stamp=max(dates)
        raw,meta=get(root,key,stamp)
        atomic_bytes(dest/(key+".kmz"),kmz(raw,meta));keys.append(key)
        print(key,stamp)
    if args.base_url:atomic_bytes(dest/"network_links.kml",network_links(args.base_url,keys,args.minutes))
    return 0 if keys else 1
def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    r=sub.add_parser("refresh")
    r.add_argument("--output",default=str(ROOT/"data/satellite/live"))
    r.add_argument("--layer",nargs="+",choices=["all",*PRODUCTS],default=["all"])
    r.add_argument("--as-of",default=(datetime.now(timezone.utc)-timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    r.add_argument("--exact");r.add_argument("--width",type=int,default=1440)
    r.add_argument("--workers",type=int,choices=[1,2,3],default=2)
    r.add_argument("--wms-xml");r.add_argument("--wmts-xml")
    e=sub.add_parser("export")
    e.add_argument("--output",default=str(ROOT/"data/satellite/live"))
    e.add_argument("--dest",default=str(ROOT/"google_earth/satellite_live"))
    e.add_argument("--base-url");e.add_argument("--minutes",type=int,default=60)
    args=parser.parse_args(argv)
    return refresh(args) if args.command=="refresh" else export(args)
if __name__=="__main__":sys.exit(main())

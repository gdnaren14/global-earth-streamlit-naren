"""One-shot acquisition and publishing: schedule externally, no background thread."""
import argparse,tempfile,json
from pathlib import Path
from . import weather_live,earthquake_live,cyclone_live,space_weather_live,air_quality_live,ocean_live
from .cache_manager import publish,write_event
from .data_validator import validate_store
from .kml_exporter import export
from .frontend_payload import write
def refresh_events(root):
    failures={}
    for name,module in (("earthquake",earthquake_live),("cyclone",cyclone_live),("space_weather",space_weather_live)):
        try:write_event(root,name,module.fetch());print("Updated",name)
        except Exception as e:failures[name]=str(e);print("Retaining prior cache:",name,e)
    return failures
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default="data/latest");sp=p.add_subparsers(dest="cmd",required=True)
    f=sp.add_parser("fetch-noaa");f.add_argument("--cycle");f.add_argument("--lead",type=int,default=0);f.add_argument("--resolution",type=float,default=1)
    sp.add_parser("events")
    a=sp.add_parser("import-cams");a.add_argument("path");a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("fetch-cams");a.add_argument("request");a.add_argument("path");a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("import-ocean");a.add_argument("path");a.add_argument("--run-time",required=True);a.add_argument("--valid-time",required=True);a.add_argument("--u",default="uo");a.add_argument("--v",default="vo");a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("export");a.add_argument("--kml",default="google_earth");a.add_argument("--frontend",default="frontend/data.json");a.add_argument("--public-base",default="")
    sp.add_parser("validate")
    args=p.parse_args(argv);root=Path(args.root)
    if args.cmd=="fetch-noaa":
        if args.lead and not args.cycle:p.error("--lead requires --cycle")
        with tempfile.TemporaryDirectory() as work:
            fields=weather_live.fetch_cycle(args.cycle,work,args.lead,args.resolution) if args.cycle else weather_live.fetch_latest(work,args.resolution)
            publish(root,fields)
    elif args.cmd=="events":return 1 if refresh_events(root) else 0
    elif args.cmd=="import-cams":air_quality_live.import_grib(args.path,root,args.resolution)
    elif args.cmd=="fetch-cams":air_quality_live.acquire(args.request,args.path,root,args.resolution)
    elif args.cmd=="import-ocean":ocean_live.import_netcdf(args.path,root,args.run_time,args.valid_time,args.u,args.v,args.resolution)
    else:
        fields=validate_store(root)
        if not fields:raise ValueError("No validated grids in selected store")
        if args.cmd=="export":export(fields,args.kml,args.public_base);write(fields,args.frontend)
        print("Validated layers:",", ".join(sorted(fields)))
    return 0
if __name__=="__main__":raise SystemExit(main())

"""One-shot acquisition and publishing: schedule externally, no background thread."""
import argparse,tempfile,json
from pathlib import Path
from . import weather_live,earthquake_live,cyclone_live,space_weather_live,air_quality_live,ocean_live
from .cache_manager import publish,write_event
from .data_validator import validate_store
from .kml_exporter import export
from .frontend_payload import write
from . import atmospheric_composition as composition,cams_request
from ._core.store import manifest
from . import marine_live as marine,marine_request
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
    a=sp.add_parser("make-cams-request");a.add_argument("output");a.add_argument("--date",required=True);a.add_argument("--time",default="00:00");a.add_argument("--lead",type=int,default=0);a.add_argument("--type",choices=("forecast","analysis"),default="forecast")
    a=sp.add_parser("fetch-cams-composition");a.add_argument("request");a.add_argument("path");a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("fetch-cams-latest");a.add_argument("path");a.add_argument("--lead",type=int,default=0);a.add_argument("--lag-hours",type=int,default=11);a.add_argument("--resolution",type=float,default=1);a.add_argument("--force",action="store_true")
    a=sp.add_parser("import-cams-composition");a.add_argument("path");a.add_argument("--request");a.add_argument("--resolution",type=float,default=1)
    sp.add_parser("cams-status")
    a=sp.add_parser("marine-plan");a.add_argument("--date",required=True)
    a=sp.add_parser("fetch-marine");a.add_argument("raw_dir");a.add_argument("--date",required=True);a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("fetch-marine-latest");a.add_argument("raw_dir");a.add_argument("--lag-days",type=int,default=1);a.add_argument("--resolution",type=float,default=1);a.add_argument("--force",action="store_true")
    a=sp.add_parser("import-marine");a.add_argument("--date",required=True);a.add_argument("--temperature",required=True);a.add_argument("--salinity",required=True);a.add_argument("--currents",required=True);a.add_argument("--surface",required=True);a.add_argument("--resolution",type=float,default=1)
    sp.add_parser("marine-status")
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
    elif args.cmd=="make-cams-request":
        cams_request.write_request(args.output,cams_request.build_request(args.date,args.time,args.lead,args.type))
    elif args.cmd=="fetch-cams-composition":
        composition.acquire(cams_request.read_request(args.request),args.path,root,args.resolution)
    elif args.cmd=="fetch-cams-latest":
        req=cams_request.latest_request(lead=args.lead,lag_hours=args.lag_hours)
        print("Candidate CAMS run/valid UTC:",cams_request.times(req))
        if args.force or not composition.already_current(root,req,args.resolution):
            composition.acquire(req,args.path,root,args.resolution)
        else:print("Validated cycle already present; skipped ADS request")
    elif args.cmd=="import-cams-composition":
        req=cams_request.read_request(args.request) if args.request else None
        composition.import_grib(args.path,root,args.resolution,req)
    elif args.cmd=="cams-status":print(json.dumps(composition.status(manifest(root)),indent=2))
    elif args.cmd=="marine-plan":print(json.dumps(marine_request.plan(args.date),indent=2))
    elif args.cmd=="fetch-marine":marine.acquire(args.date,args.raw_dir,root,args.resolution)
    elif args.cmd=="fetch-marine-latest":
        date=marine_request.latest_day(lag_days=args.lag_days);print("Candidate Marine UTC day:",date)
        if args.force or not marine.already_current(root,date,args.resolution):marine.acquire(date,args.raw_dir,root,args.resolution)
        else:print("Validated Marine date already present; skipped download")
    elif args.cmd=="import-marine":
        marine.import_files({k:getattr(args,k) for k in ("temperature","salinity","currents","surface")},root,args.date,args.resolution)
    elif args.cmd=="marine-status":print(json.dumps(marine.status(manifest(root)),indent=2))
    elif args.cmd=="import-ocean":ocean_live.import_netcdf(args.path,root,args.run_time,args.valid_time,args.u,args.v,args.resolution)
    else:
        fields=validate_store(root)
        if not fields:raise ValueError("No validated grids in selected store")
        if args.cmd=="export" and any(s.meta["kind"]!="model" for s in fields.values()):raise ValueError("Synthetic stores cannot be exported by provider scheduler")
        if args.cmd=="export":export(fields,args.kml,args.public_base);write(fields,args.frontend)
        print("Validated layers:",", ".join(sorted(fields)))
    return 0
if __name__=="__main__":raise SystemExit(main())

"""CLI: explicit acquisition, validation, publication, export."""
import argparse,json,sys
from pathlib import Path
from datetime import timedelta
from . import noaa,cams
from .decode import decode_grib,decode_netcdf
from .store import publish,manifest,read_field,atomic_bytes
from .render import kmz_bytes,network_link,VISIBLE
from .demo import demo

def main(argv=None):
    p=argparse.ArgumentParser(prog="python -m live_b.cli")
    sp=p.add_subparsers(dest="cmd",required=True)
    def root(q,default="data/model"):q.add_argument("--root",default=default)
    def res(q):q.add_argument("--resolution",type=float,default=1.0)
    q=sp.add_parser("fetch-noaa");root(q);res(q)
    q.add_argument("--cycle",default="auto",help="YYYYMMDDHH UTC or auto")
    q.add_argument("--lead",type=int,default=0);q.add_argument("--product",choices=["both","atmos","wave"],default="both")
    q.add_argument("--raw-dir",default="work/raw")
    q=sp.add_parser("fetch-cams");root(q);res(q);q.add_argument("--request",required=True);q.add_argument("--raw",required=True)
    for cmd in ("import-grib","import-netcdf"):
        q=sp.add_parser(cmd);root(q);res(q);q.add_argument("path");q.add_argument("--product",choices=["atmos","wave","cams"],required=True)
        q.add_argument("--kind",choices=["model","synthetic"],default="model")
        if cmd=="import-netcdf":
            q.add_argument("--variables",required=True,help='JSON e.g. {"pm25":"pm2p5","pm10":"pm10"}')
            q.add_argument("--run-time");q.add_argument("--valid-time")
    q=sp.add_parser("demo");root(q,"data/demo");res(q)
    q=sp.add_parser("export");root(q);q.add_argument("--out",default="exports");q.add_argument("--layer",choices=[*VISIBLE,"all"],default="all")
    q=sp.add_parser("networklink");q.add_argument("url");q.add_argument("--out",default="live_networklink.kml");q.add_argument("--interval",type=int,default=1800)
    q=sp.add_parser("status");root(q)
    a=p.parse_args(argv)
    if a.cmd=="fetch-noaa":
        products=("atmos","wave") if a.product=="both" else (a.product,)
        errors=[]
        for cycle in noaa.latest_candidates() if a.cycle=="auto" else [a.cycle]:
            try:
                run=noaa.cycle_parse(cycle);valid=run+timedelta(hours=a.lead);fields={}
                for product in products:
                    path=Path(a.raw_dir)/f"{product}_{cycle}_f{a.lead:03d}.grib2"
                    info=noaa.download(cycle,a.lead,product,path)
                    fields.update(decode_grib(path,product,a.resolution,info["url"],run.isoformat(),valid.isoformat()))
                publish(a.root,fields);print(f"Published {', '.join(fields)} | {cycle} | lead {a.lead}h");return
            except Exception as e:
                errors.append(f"{cycle}: {type(e).__name__}: {e}",);print(errors[-1],file=sys.stderr)
        raise RuntimeError("No validated cycle acquired; existing manifest unchanged")
    elif a.cmd=="fetch-cams":
        cams.retrieve(a.request,a.raw)
        fields=decode_grib(a.raw,"cams",a.resolution,"https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts")
        publish(a.root,fields)
    elif a.cmd=="import-grib":publish(a.root,decode_grib(a.path,a.product,a.resolution,kind=a.kind))
    elif a.cmd=="import-netcdf":publish(a.root,decode_netcdf(a.path,a.product,json.loads(a.variables),a.resolution,a.kind,a.run_time,a.valid_time))
    elif a.cmd=="demo":publish(a.root,demo(a.resolution))
    elif a.cmd=="export":
        m=manifest(a.root);keys=[k for k in VISIBLE if k in m["layers"] and (a.layer=="all" or k==a.layer)]
        if not keys:raise ValueError("No matching validated field")
        for k in keys:
            s=read_field(a.root,k,m);u=v=None
            if k=="wind" and {"u10","v10"}<=set(m["layers"]):
                u=read_field(a.root,"u10",m);v=read_field(a.root,"v10",m)
            path=atomic_bytes(Path(a.out)/(k+".kmz"),kmz_bytes(s,u,v));print(path)
    elif a.cmd=="networklink":print(atomic_bytes(a.out,network_link(a.url,a.interval)))
    elif a.cmd=="status":print(json.dumps(manifest(a.root),indent=2))
if __name__=="__main__":
    try:main()
    except Exception as e:print(f"FAILED: {type(e).__name__}: {e}",file=sys.stderr);sys.exit(1)

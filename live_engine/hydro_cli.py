"""Global hydrological model/observation archive and export commands."""
import argparse,json
from pathlib import Path
from . import hydro_catalog as H,hydro_import as I,hydro_cds as C,hydro_noaa as N,hydro_basin as B,hydro_export as E,hydro_science as S
from .data_validator import validate_store
from ._core.store import read_field,atomic_bytes
def fields(s):return s.split(",")
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("import-netcdf");a.add_argument("file");a.add_argument("--source",required=True,choices=sorted(H.DIRECT|H.HARMONIZED));a.add_argument("--fields",required=True);a.add_argument("--start",required=True);a.add_argument("--end",required=True);a.add_argument("--reference",choices=("start","center","end"),default="end");a.add_argument("--resolution",type=float,default=1);a.add_argument("--product-id");a.add_argument("--source-url");a.add_argument("--processing");a.add_argument("--soil-depth");a.add_argument("--baseline");a.add_argument("--quality-mask-note")
    a=sub.add_parser("era5-plan");a.add_argument("--day",required=True)
    a=sub.add_parser("fetch-era5");a.add_argument("--day",required=True);a.add_argument("--output",required=True);a.add_argument("--resolution",type=float,default=1)
    a=sub.add_parser("fetch-glofas");a.add_argument("--request",required=True);a.add_argument("--start",required=True);a.add_argument("--end",required=True);a.add_argument("--output",required=True);a.add_argument("--resolution",type=float,default=1)
    a=sub.add_parser("import-noaa-rate");a.add_argument("archive")
    a=sub.add_parser("fetch-noaa-apcp");a.add_argument("--cycle",required=True);a.add_argument("--lead",type=int,default=6);a.add_argument("--output",required=True);a.add_argument("--resolution",type=float,default=1)
    a=sub.add_parser("accumulate");a.add_argument("stores",nargs="+")
    a=sub.add_parser("drought-z");a.add_argument("--target",required=True);a.add_argument("--baseline-stores",nargs="+",required=True)
    a=sub.add_parser("import-basins");a.add_argument("file");a.add_argument("--product-id",required=True);a.add_argument("--source-url",required=True);a.add_argument("--processing",required=True)
    a=sub.add_parser("export-basins");a.add_argument("--output",required=True)
    a=sub.add_parser("export");a.add_argument("--output",required=True)
    sub.add_parser("validate")
    x=p.parse_args(argv);root=Path(x.root)
    if x.cmd=="era5-plan":
        q,a,b=C.era5_daily_request(x.day);print(json.dumps({"dataset":C.DATASETS["era5_land"],"request":q,"period_start":a,"period_end":b},indent=2));return 0
    if x.cmd=="import-netcdf":
        fs=I.read_netcdf(x.file,x.source,fields(x.fields),x.start,x.end,x.reference,resolution=x.resolution,product_id=x.product_id,source_url=x.source_url,processing=x.processing,soil_depth=x.soil_depth,baseline=x.baseline,quality_mask_note=x.quality_mask_note)
        I.publish_hydro(root,fs)
    elif x.cmd=="fetch-era5":
        q,a,b=C.era5_daily_request(x.day);C.retrieve("era5_land",q,x.output,a,b,root,list(H.SOURCES["era5_land"][3]),x.resolution)
    elif x.cmd=="fetch-glofas":
        q=json.loads(Path(x.request).read_text());C.retrieve("glofas",q,x.output,x.start,x.end,root,["hydro_discharge"],x.resolution)
    elif x.cmd=="import-noaa-rate":I.publish_hydro(root,{"hydro_precip_rate":N.from_noaa_rate(x.archive)})
    elif x.cmd=="fetch-noaa-apcp":I.publish_hydro(root,{"hydro_total_precip":N.acquire(x.cycle,x.lead,x.output,x.resolution)})
    elif x.cmd=="accumulate":I.publish_hydro(root,{"hydro_total_precip":S.accumulate([read_field(a,"hydro_total_precip") for a in x.stores])})
    elif x.cmd=="drought-z":I.publish_hydro(root,{"hydro_drought_z":S.drought_z(read_field(x.target,"hydro_total_precip"),[read_field(a,"hydro_total_precip") for a in x.baseline_stores])})
    elif x.cmd=="import-basins":B.save(root,B.read(x.file,"model",x.product_id,x.source_url,x.processing));return 0
    elif x.cmd=="export-basins":atomic_bytes(x.output,B.kml(B.load(root)));return 0
    elif x.cmd=="export":E.export(validate_store(root),x.output)
    fs=validate_store(root)
    if not fs or set(fs)-set(H.HYDRO_FIELDS):raise ValueError("No hydrological fields or mixed archive")
    print(json.dumps({k:{"kind":s.meta["kind"],"start":s.meta["period_start"],"end":s.meta["period_end"],"source":s.meta["source"],"units":s.meta["units"]} for k,s in fs.items()},indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())

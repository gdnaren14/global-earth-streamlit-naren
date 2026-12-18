"""Timeline acquisition, archive validation and local/hosted export."""
import argparse,json
from pathlib import Path
from . import timeline_acquire as A,timeline_archive as T,timeline_exporter as E
from ._core.noaa import latest_candidates
from ._core.store import atomic_bytes
from ._core.render import VISIBLE
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True);sp=p.add_subparsers(dest="cmd",required=True)
    a=sp.add_parser("fetch-noaa");a.add_argument("--cycle",required=True);a.add_argument("--leads",default="0,6,12,18,24");a.add_argument("--cadence",type=int,default=6);a.add_argument("--resolution",type=float,default=1);a.add_argument("--atmos-only",action="store_true")
    a=sp.add_parser("fetch-noaa-latest");a.add_argument("--leads",default="0,6,12,18,24");a.add_argument("--cadence",type=int,default=6);a.add_argument("--resolution",type=float,default=1);a.add_argument("--atmos-only",action="store_true")
    a=sp.add_parser("fetch-history");a.add_argument("--cycles",required=True);a.add_argument("--cadence",type=int,default=6);a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("fetch-marine");a.add_argument("--days",required=True);a.add_argument("--raw-dir",required=True);a.add_argument("--resolution",type=float,default=1)
    a=sp.add_parser("import-stores");a.add_argument("--mode",choices=sorted(T.MODES),required=True);a.add_argument("--cadence",type=int,required=True);a.add_argument("stores",nargs="+")
    a=sp.add_parser("export");a.add_argument("--output",required=True);a.add_argument("--layer",choices=VISIBLE,required=True)
    sp.add_parser("validate");sp.add_parser("status")
    x=p.parse_args(argv);root=Path(x.root)
    if x.cmd=="fetch-noaa":idx=A.forecast(root,x.cycle,A.leads(x.leads),x.cadence,x.resolution,atmos_only=x.atmos_only)
    elif x.cmd=="fetch-noaa-latest":
        errors=[]
        for c in latest_candidates(count=3):
            try:idx=A.forecast(root,c,A.leads(x.leads),x.cadence,x.resolution,atmos_only=x.atmos_only);break
            except Exception as e:errors.append(f"{c}: {e}")
        else:raise RuntimeError("No consistent NOAA cycle: "+"; ".join(errors))
    elif x.cmd=="fetch-history":idx=A.history(root,x.cycles.split(","),x.cadence,x.resolution)
    elif x.cmd=="fetch-marine":idx=A.ocean(root,x.days.split(","),x.raw_dir,x.resolution)
    elif x.cmd=="import-stores":idx=A.from_stores(root,x.stores,x.mode,x.cadence)
    elif x.cmd=="status":idx=T.read_index(root)
    else:
        idx,frames=T.load_series(root)
        if x.cmd=="export":
            if idx["kind"]!="model":raise ValueError("Provider export does not accept synthetic sequences")
            stem=E.write(idx,frames,x.layer,x.output);print("Exported",stem)
    print(json.dumps({"mode":idx["mode"],"kind":idx["kind"],"frames":[r["valid"] for r in idx["frames"]],"fields":list(idx["fields"]),"gaps":T.gaps(idx)},indent=2));return 0
if __name__=="__main__":raise SystemExit(main())

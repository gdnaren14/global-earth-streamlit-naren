"""Offline exports from authorized normalized data; see the README and CSV templates."""
import sys,argparse
from pathlib import Path
import pandas as pd,numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from live_engine.coastal_v10d import terrain as t,satellite as s,exports as e
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("mode",choices=["terrain","watershed","network","water","sar","swot"]);a.add_argument("input",type=Path);a.add_argument("output",type=Path);a.add_argument("--source",required=True,help="Acquisition dates, product/source and preprocessing provenance");a.add_argument("--row",type=int,default=0);a.add_argument("--column",type=int,default=0);a.add_argument("--area",type=float,default=200);a.add_argument("--threshold",type=float,default=-17);a.add_argument("--drop",type=float,default=3);a.add_argument("--flags",type=int,nargs="+");args=a.parse_args()
    if not args.source.strip():a.error("Source cannot be empty")
    if args.output.suffix.lower()!=".kmz":a.error("Output must end in .kmz")
    raw=args.input.read_bytes();source="User source: "+args.source+"; research only, not independently validated."
    if args.mode in ("terrain","watershed","network"):
        g=t.dem(raw);r=t.drainage(g)
        if args.mode=="terrain":out=e.grid_kmz(g,g.z,"User DEM",source,"terrain")
        elif args.mode=="watershed":out=e.grid_kmz(g,np.where(t.watershed(g,r,args.row,args.column),1.,np.nan),"Computed unconditioned D8 watershed",source,"winter",0,1)
        else:out=e.network_kmz(t.network(g,r,args.area),"Computed D8 drainage",source)
    elif args.mode=="swot":
        if args.flags is None:a.error("Explicit product-specific accepted flags required")
        d=t.read_csv(raw,["feature_id","granule_id","time_utc","latitude","longitude","wse_m","quality_flag","vertical_reference","source"])
        x=s.swot(d,args.flags);x=x[x.accepted].copy()
        if x.empty:a.error("No accepted observations")
        x["time_utc"]=x.time_utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ");out=e.points_kmz(x.to_dict("records"),"User SWOT accepted samples",source,"wse_m","feature_id","time_utc")
    else:
        sar=args.mode=="sar";cols=["latitude","longitude"]+(["before_db","after_db","valid_mask"] if sar else ["before_water","after_water"])
        g,z,areas=s.class_change(t.read_csv(raw,cols),sar,args.threshold,args.drop)
        from matplotlib.colors import ListedColormap
        cm=ListedColormap(["#d2cbb9","#237fba","#ed9947","#11b4ad"]+(["#7960a1"] if sar else []));out=e.grid_kmz(g,z,"Paired masks, candidate water change",source+"; 0 other; 1 persistent; 2 lost; 3 candidate new"+("; 4 uncertain" if sar else ""),cm,0,4 if sar else 3);print(areas)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(out);print(args.output)
if __name__=="__main__":main()

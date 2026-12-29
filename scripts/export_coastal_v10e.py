"""Google Earth export of authorized IMD-style normalized CSV or NetCDF slice."""
from pathlib import Path
import sys,argparse
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from live_engine.coastal_v10e import imd,exports as e
import math
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input",type=Path);p.add_argument("output",type=Path);p.add_argument("--source",required=True);p.add_argument("--date-label");p.add_argument("--var");p.add_argument("--lat",default="lat");p.add_argument("--lon",default="lon");p.add_argument("--time",default="time");p.add_argument("--index",type=int,default=0);p.add_argument("--stride",type=int,default=1);a=p.parse_args()
    if not a.source.strip() or a.output.suffix.lower()!=".kmz":p.error("Source and .kmz output required")
    raw=a.input.read_bytes()
    if a.input.suffix.lower()==".csv":
        if not a.date_label:p.error("CSV requires date label and product accumulation convention in source")
        d=imd.csv_grid(raw);label=a.date_label
    else:
        if not a.var:p.error("Provide --var matching rainfall variable name")
        d,label,_=imd.nc_grid(raw,a.var,a.lat,a.lon,a.time,a.index,a.stride)
    stride=max(1,math.ceil(len(d)/2000));d=d.iloc[::stride]
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes(e.points(d,"User supplied rainfall grid samples",a.source+" | date label "+label+f" | export stride {stride}","rain_mm","mm"))
    print(a.output)
if __name__=="__main__":main()

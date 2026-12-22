"""On-demand one-event USGS ShakeMap CSV/KML export. No scheduled polling."""
import argparse,csv,json
from pathlib import Path
from live_engine.seismic_v10c.shakemap import fetch_event_grid,sample_grid,event_url
from live_engine.seismic_v10c.regional import points_kml
def main():
    arg=argparse.ArgumentParser();arg.add_argument("event_id");arg.add_argument("--output",default="data/seismic_v10c/queries");args=arg.parse_args()
    event_url(args.event_id)
    meta,grid=fetch_event_grid(args.event_id)
    if meta is None:
        print("No supported ShakeMap product listed for this USGS event");return
    out=Path(args.output)/args.event_id
    out.mkdir(parents=True,exist_ok=True)
    (out/"metadata.json").write_text(json.dumps(meta,indent=2))
    for key in grid["fields"]:
        lon,lat,v,unit=sample_grid(grid,key,10000)
        rows=[{"lon":float(x),"lat":float(y),"value":float(z)} for x,y,z in zip(lon,lat,v)]
        with (out/(key+".csv")).open("w") as f:
            w=csv.DictWriter(f,fieldnames=["lon","lat","value"]);w.writeheader();w.writerows(rows)
        (out/(key+".kml")).write_bytes(points_kml("Published ShakeMap "+key,rows,"value",unit,json.dumps(meta)+"; sampled model/observation nodes, not site measurements"))
    print(meta)
if __name__=="__main__":main()

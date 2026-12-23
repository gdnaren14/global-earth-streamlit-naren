"""Loopback SPA and KML feed with optional local processed deformation CSVs."""
from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from http.server import ThreadingHTTPServer
from scripts import serve_tectonic_v10b as server
from live_engine.tectonic_v10c import deformation as d,layers,evidence
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8767)
    parser.add_argument("--insar",type=Path)
    parser.add_argument("--gnss",type=Path)
    parser.add_argument("--historical",type=Path)
    parser.add_argument("--provenance",help="Required source/measurement frame and permission description for imports")
    parser.add_argument("--los-sign",choices=["toward","away"],help="Required for LOS input")
    args=parser.parse_args()
    if (args.insar or args.gnss or args.historical) and not args.provenance:parser.error("Provide --provenance for authorized local inputs")
    if args.insar:
        if not args.los_sign:parser.error("--los-sign is required for LOS data")
        all_rows=d.insar(args.insar.read_bytes())
        pairs={(r["start_utc"],r["end_utc"]) for r in all_rows}
        if len(pairs)!=1:parser.error("Select one acquisition interval in the CSV first")
        server.LAYERS.extend(layers.los_layers(all_rows,args.provenance+" | positive "+args.los_sign+" sensor"))
    if args.gnss:
        vel,skip=d.velocities(d.gnss(args.gnss.read_bytes()))
        if skip:print("Excluded insufficiently sampled stations:",", ".join(skip))
        server.LAYERS.extend(layers.gnss_layers(vel,args.provenance))
    if args.historical:
        rows=evidence.historical(args.historical.read_bytes())
        server.LAYERS.append(d.points_layer(rows,"Dated historical records",["id","title","time","category","reference"],"#e6ae62",args.provenance))
    with ThreadingHTTPServer(("127.0.0.1",args.port),server.Handler) as http:
        print(f"Local deformation atlas: http://127.0.0.1:{args.port}/",flush=True)
        print(f"Live KML: http://127.0.0.1:{args.port}/live_timeline.kml",flush=True)
        http.serve_forever()
if __name__=="__main__":main()

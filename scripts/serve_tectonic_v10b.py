"""Local GIS SPA + timed Google Earth KML, optional authorized local GIS layers."""
from pathlib import Path
import sys,time,threading,urllib.parse,argparse,json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.tectonic_v10a import engine as a
from live_engine.tectonic_v10b import gis,map_view,exports
LAYERS=[];CACHE={};LOCK=threading.Lock()
def base_layers():
    co=a.load("coastlines.geojson")["features"]
    b=[{"type":"Feature","geometry":{"type":"LineString","coordinates":x["coordinates"]},"properties":{"name":x["name"]}} for x in a.select_boundaries("IN")]
    pts=[{"type":"Feature","geometry":{"type":"Point","coordinates":[x["lon"],x["lat"]]},"properties":{"name":x["district"],"plate":x["plate"]}} for x in a.districts()]
    return [dict(name="Natural Earth coastline",features=co,color="#8298a8"),dict(name="PB2002 plate boundary model",features=b,color="#f6b763"),dict(name="District HQ reference",features=pts,color="#67bfdf")]
def fetch(days):
    with LOCK:
        if days not in CACHE or time.monotonic()-CACHE[days][0]>=300:
            r=a.fetch_catalogue("Karnataka and surroundings",days,0)
            CACHE[days]=(time.monotonic(),r)
        return CACHE[days][1]
class Handler(BaseHTTPRequestHandler):
    def send_data(self,code,data,mime):
        self.send_response(code);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(data)
    def json(self,code,d):self.send_data(code,json.dumps(d,allow_nan=False).encode(),"application/json")
    def do_GET(self):
        u=urllib.parse.urlsplit(self.path)
        if u.path=="/":
            self.send_data(200,map_view.render(base_layers()+LAYERS,[],timeline=True,standalone=True).encode(),"text/html; charset=utf-8");return
        if u.path not in ("/events","/live_timeline.kml"):self.json(404,{"error":"Unknown route"});return
        try:
            days=int(urllib.parse.parse_qs(u.query).get("days",["7"])[0])
            if days not in (1,7,30):raise ValueError
        except ValueError:self.json(400,{"error":"Allowed lookback: 1,7,30 days"});return
        try:r=fetch(days)
        except Exception as e:self.json(503,{"error":"Provider fetch failed ("+type(e).__name__+")"});return
        if u.path=="/events":self.json(200,r)
        else:self.send_data(200,exports.export(LAYERS,r["events"],"USGS; retrieved "+r["retrieved"]+"; operator-supplied GIS if configured"),"application/vnd.google-earth.kml+xml")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8766)
    for k in ("district","fault","geology"):p.add_argument("--"+k,type=Path)
    p.add_argument("--source-label",default="Operator-supplied local layer (source not independently verified)")
    args=p.parse_args()
    for k,color in [("district","#63bbdf"),("fault","#f6a45a"),("geology","#86c985")]:
        path=getattr(args,k)
        if path:
            l=gis.read_layer(path.read_bytes(),path.name,k)
            LAYERS.append(dict(name="Imported "+k,features=l["features"],color=color,provenance=args.source_label))
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as s:
        print(f"Local SPA at http://127.0.0.1:{args.port}/; live KML /live_timeline.kml",flush=True);s.serve_forever()
if __name__=="__main__":main()

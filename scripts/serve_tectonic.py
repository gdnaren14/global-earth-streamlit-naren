"""Local standalone SPA and Google Earth live KML endpoint.

Run from repository root. Serves only named routes on loopback.
Upstream catalogues cached for 5 min; no synthetic or stale response labeled fresh.
"""
from pathlib import Path
import sys,json,time,threading,urllib.parse,argparse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.tectonic_v10a import engine as e, map_view, kml

CACHE={}; LOCK=threading.Lock()
def catalogue(scope,days,minmag=0):
    key=(scope,days,minmag)
    with LOCK:
        if key not in CACHE or time.monotonic()-CACHE[key][0]>=300:
            result=e.fetch_catalogue(scope,days,minmag)
            CACHE[key]=(time.monotonic(),result)
        return CACHE[key][1]
def coastlines():
    values=[]
    for f in e.load("coastlines.geojson")["features"]:
        g=f["geometry"]
        if g["type"]=="LineString":values.append(g["coordinates"])
        elif g["type"]=="MultiLineString":values.extend(g["coordinates"])
    return values
def index():
    return map_view.render(e.boundaries(),coastlines(),[],e.regions(),(55,105,0,40),standalone=True).encode()
class Handler(BaseHTTPRequestHandler):
    def response(self,status,data,mime):
        self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(data)
    def output_json(self,status,val):self.response(status,json.dumps(val,ensure_ascii=True,allow_nan=False).encode(),"application/json; charset=utf-8")
    def do_GET(self):
        u=urllib.parse.urlsplit(self.path);q=urllib.parse.parse_qs(u.query)
        if u.path=="/":self.response(200,index(),"text/html; charset=utf-8");return
        if u.path=="/static_atlas.kmz":self.response(200,kml.kmz(kml.export(e.select_boundaries("IN"),e.regions(),e.districts(),[],"Static regional context")),"application/vnd.google-earth.kmz");return
        if u.path not in ("/events","/live_events.kml"):self.output_json(404,{"error":"Unknown endpoint"});return
        try:
            scope=q.get("scope",["South Asia"])[0];days=int(q.get("days",["7"])[0])
            if scope not in e.BOUNDS or days not in (1,7,30):raise ValueError
        except ValueError:self.output_json(400,{"error":"Invalid scope or days; allowed: 1,7,30"});return
        try:result=catalogue(scope,days)
        except Exception as exc:self.output_json(503,{"error":f"Upstream unavailable ({type(exc).__name__})"});return
        if u.path=="/events":
            rows=[dict(r,depth_class=e.depth_bin(r["depth"]),mag_class=e.mag_bin(r["mag"])) for r in result["events"]]
            self.output_json(200,dict(result,events=rows))
        else:
            self.response(200,kml.export([],[],[],result["events"],f'USGS {scope}; last {days} days; retrieved {result["retrieved"]} UTC'),"application/vnd.google-earth.kml+xml")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=8765);args=p.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        print(f"Local SPA: http://127.0.0.1:{args.port}/",flush=True)
        print(f"Google Earth feed: http://127.0.0.1:{args.port}/live_events.kml",flush=True)
        server.serve_forever()
if __name__=="__main__":main()

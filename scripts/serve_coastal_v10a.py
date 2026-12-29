"""Local loopback dynamic coastal SPA with provider status, JSON and KML endpoints."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse,json,time,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from live_engine.coastal_v10a import coastline as c,providers as p,maps,kml,analysis as a
CACHE={};LOCK=threading.Lock()
KINDS={"weather":("weather","temperature_2m"),"rain":("weather","precipitation"),"marine":("marine","wave_height"),"river":("river","river_discharge")}
def fetch(kind,lat,lon):
    if kind not in (*KINDS,"cyclones"):raise ValueError("Invalid layer")
    lat,lon=c.coords(lat,lon)
    key=(kind,lat,lon)
    with LOCK:
        if key in CACHE and time.monotonic()-CACHE[key][0]<900:return CACHE[key][1]
        if kind=="cyclones":
            r=p.get_gdacs()
            markers=[maps.marker(e["lat"],e["lon"],e["title"],e["alert"]+" · "+e["published"]) for e in r["events"] if e["event_type"]=="TC"]
            result=dict(markers=markers,points=markers,unit="",extent=[-180,180,-85,85],source=r["source"],retrieved=r["retrieved"],note="Reported geolocated events, not cyclone forecast tracks.",summary=f"{len(markers)} mapped event entries. Empty feed is not proof of no hazards.")
        else:
            provider,var=KINDS[kind];s=p.get_series(provider,[(lat,lon)],[var],3,0)[0]
            i=a.nearest_hour(s,p.now().isoformat());v=s["series"][var][i];u=s["units"][var]
            markers=[maps.marker(lat,lon,"Requested point"),maps.marker(*s["grid"],"Model grid",f"{var}: {v} {u} · {s['times'][i]}",v)]
            result=dict(markers=markers,points=kml.series_points(s,var),unit=u,extent=maps.local_extent(lat,lon),source=s["source"],retrieved=s["retrieved"],note="Model data; not observations or official warnings.",summary="\n".join(f"{t}  {x if x is not None else 'Missing'} {u}" for t,x in zip(s["times"],s["series"][var])),series=s)
        if len(CACHE)>=100:CACHE.pop(next(iter(CACHE)))
        CACHE[key]=(time.monotonic(),result)
        return result
class Handler(BaseHTTPRequestHandler):
    def send(self,code,b,mime):
        self.send_response(code);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(b)
    def js(self,code,data):self.send(code,json.dumps(data,allow_nan=False).encode(),"application/json")
    def do_GET(self):
        u=urlsplit(self.path)
        if u.path=="/":
            ms=[maps.marker(y,x,n,"Approximate city reference") for n,(y,x) in c.SITES.items()]
            self.send(200,maps.render(ms,standalone=True,title="Global coastal observatory",scale=50,rivers=True).encode(),"text/html; charset=utf-8");return
        if u.path=="/coastline.kml":self.send(200,kml.kml(),"application/vnd.google-earth.kml+xml");return
        if u.path not in ("/data","/live.kml"):self.js(404,{"error":"Unknown route"});return
        try:
            q=parse_qs(u.query);kind=q.get("kind",["weather"])[0]
            lat,lon=c.coords(q.get("lat",[12.91])[0],q.get("lon",[74.85])[0])
            if kind not in (*KINDS,"cyclones"):raise ValueError("Invalid layer")
        except (ValueError,TypeError):self.js(400,{"error":"Invalid layer or coordinates"});return
        try:r=fetch(kind,lat,lon)
        except Exception as e:self.js(503,{"error":"Provider fetch failed ("+type(e).__name__+"). No fallback data."});return
        if u.path=="/live.kml":self.send(200,kml.kml(r["points"],title=r["source"],scale=50 if kind=="river" else 110,rivers=kind=="river"),"application/vnd.google-earth.kml+xml")
        else:self.js(200,r)
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--port",type=int,default=8768);args=parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        print(f"Coastal SPA: http://127.0.0.1:{args.port}/",flush=True);server.serve_forever()
if __name__=="__main__":main()

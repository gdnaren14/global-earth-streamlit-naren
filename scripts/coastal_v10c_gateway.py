"""Local-only NetworkLink serving fresh modeled discharge KMZ; no fake fallback."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
from functools import lru_cache
import argparse,time
from live_engine.coastal_v10c import providers as p,exports as x
@lru_cache(maxsize=16)
def fetch(site,bucket):
    obj=p.discharge([(site,*p.SITES[site])],7,0)
    return x.samples(p.rows(obj),"GloFAS model samples","river_discharge","m³/s","Provider model; not observation or warning; retrieved "+obj["retrieved"],lat="grid_lat",lon="grid_lon",stamp="valid_utc",label="site")
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u=urlsplit(self.path);args=parse_qs(u.query);site=args.get("site",["Netravati near Mangaluru"])[0]
        if u.path!="/discharge.kmz" or site not in p.SITES:self.send_error(400,"Invalid layer or site");return
        try:data=fetch(site,int(time.time()//900))
        except Exception:self.send_error(502,"Provider unavailable");return
        self.send_response(200);self.send_header("Content-Type","application/vnd.google-earth.kmz");self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
def main():
    q=argparse.ArgumentParser();q.add_argument("--port",type=int,default=8770);a=q.parse_args()
    print(f"Loopback http://127.0.0.1:{a.port}/discharge.kmz");ThreadingHTTPServer(("127.0.0.1",a.port),Handler).serve_forever()
if __name__=="__main__":main()

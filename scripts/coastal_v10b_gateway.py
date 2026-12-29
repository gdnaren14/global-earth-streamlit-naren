"""Loopback-only Google Earth Pro network link: current NASA WMS-derived KML/KMZ."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datetime import datetime,timezone,timedelta,date
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from functools import lru_cache
import argparse,time
from live_engine.coastal_v10b import engine as e,exports as x
@lru_cache(maxsize=32)
def fetch(kind,day,extent,bucket):
    image,source=e.wms(kind,day,extent)
    return x.overlay(image,extent,e.LAYERS[kind],source+" | archived provider imagery (date)",day,(e.DATA/f"{kind}_legend.png").read_bytes())
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url=urlsplit(self.path)
        try:
            if url.path!="/overlay.kmz":self.send_error(404);return
            p=parse_qs(url.query);kind=p.get("kind",["rain"])[0]
            day=p.get("date",[(datetime.now(timezone.utc).date()-timedelta(days=2)).isoformat()])[0]
            ext=e.bbox([float(x) for x in p.get("bbox",["65,5,100,30"])[0].split(",")])
            data=fetch(kind,day,ext,int(time.time()//900))
            self.send_response(200);self.send_header("Content-Type","application/vnd.google-earth.kmz");self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
        except Exception as exc:self.send_error(502,"Provider request failed")
def main():
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8769);a=p.parse_args()
    print(f"Loopback gateway http://127.0.0.1:{a.port}/overlay.kmz");ThreadingHTTPServer(("127.0.0.1",a.port),Handler).serve_forever()
if __name__=="__main__":main()

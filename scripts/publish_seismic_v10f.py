"""Publish a local collector snapshot or supplied calibrated SI acceleration file.
Explicit invocation, never transmit a file on import. One station per process."""
import argparse,os,time,getpass
from pathlib import Path
from live_engine.seismic_v10f.client import GatewayClient,GatewayError
from live_engine.seismic_v10f.processing import from_snapshot,accelerometer_csv
def main():
 p=argparse.ArgumentParser();p.add_argument("--station-id",required=True)
 p.add_argument("--snapshot",default="data/seismic_v10e/runtime/current.json")
 p.add_argument("--csv");p.add_argument("--stream");p.add_argument("--axis",choices=["east","north","up"],default="up");p.add_argument("--rate",type=float)
 p.add_argument("--synthetic",action="store_true");p.add_argument("--watch",action="store_true");a=p.parse_args()
 if a.csv and (a.stream is None or a.rate is None or a.watch):p.error("CSV requires --stream and --rate; one-shot only")
 c=GatewayClient(os.environ.get("SEISMIC_GATEWAY_URL","http://127.0.0.1:8765"),os.environ.get("SEISMIC_STATION_TOKEN") or getpass.getpass("Station token: "))
 last=None;heartbeat=0
 while True:
  try:
   if time.monotonic()-heartbeat>=30 or not a.watch:
    c.heartbeat(a.station_id);heartbeat=time.monotonic()
   path=Path(a.csv or a.snapshot);m=path.stat().st_mtime_ns
   if m!=last:
    v=accelerometer_csv(path.read_bytes(),a.stream,a.axis,a.rate,a.synthetic) if a.csv else from_snapshot(path)
    d=c.ingest(a.station_id,v);print("Accepted",d["packet_id"],d["samples"],"duplicate",d["duplicate"],flush=True);last=m
  except Exception as e:
   print("Publish not completed:",type(e).__name__,str(e),flush=True)
   if not a.watch or isinstance(e,ValueError) or (isinstance(e,GatewayError) and e.status not in (0,429,502,503,504)):return 1
  if not a.watch:return 0
  time.sleep(10)
if __name__=="__main__":raise SystemExit(main())

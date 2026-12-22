"""Export local collector or historical replay to Google Earth.
Run repeatedly only on the local snapshot file; no server queries."""
import argparse,os,time,tempfile
from pathlib import Path
from live_engine.seismic_v10e.stream import DATA,load_snapshot
from live_engine.seismic_v10e.exports import snapshot_kml,local_link
def write(p,raw):
 p.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:f.write(raw);tmp=Path(f.name)
 try:os.replace(tmp,p)
 finally:
  if tmp.exists():tmp.unlink()
def main():
 a=argparse.ArgumentParser();a.add_argument("--replay",action="store_true");a.add_argument("--watch",action="store_true");args=a.parse_args()
 source=DATA/"fixtures/anmo_replay.json" if args.replay else DATA/"runtime/current.json"
 out=DATA/"runtime/current.kml";last=None
 while True:
  try:
   m=source.stat().st_mtime_ns
   if m!=last:
    d=load_snapshot(source);write(out,snapshot_kml(d));write(out.with_name("network_link.kml"),local_link(out));last=m
    print(out,d["kind"],d["status"],flush=True)
  except (OSError,ValueError,KeyError) as e:
   print("No new valid snapshot:",e,flush=True)
   if not args.watch:return 1
  if not args.watch:return 0
  time.sleep(5)
if __name__=="__main__":raise SystemExit(main())

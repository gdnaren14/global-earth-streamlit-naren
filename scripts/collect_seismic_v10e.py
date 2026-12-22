"""Run collector on one dedicated host; Streamlit reads the atomic local snapshot.
Do not schedule multiple collectors or poll Dataselect continuously."""
import argparse,os
from pathlib import Path
from live_engine.seismic_v10e.stream import DATA,capture,replay,save_snapshot
from live_engine.seismic_v10d.sources import DATA as PREV
def main():
    p=argparse.ArgumentParser();p.add_argument("--sid",default="IU.ANMO.00.BHZ");p.add_argument("--duration",type=int,default=60);p.add_argument("--retention",type=int,default=120);p.add_argument("--replay",action="store_true")
    a=p.parse_args();output=DATA/"runtime/current.json"
    output.parent.mkdir(parents=True,exist_ok=True);lock=output.with_name("collector.lock")
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:
        print("Collector lock exists; stop existing process before removing stale lock.");return 1
    try:
        with os.fdopen(fd,"w") as f:f.write(str(os.getpid()))
        if a.replay:
            d=replay((PREV/"snapshots/anmo_historical.mseed").read_bytes(),a.sid,a.retention)
            save_snapshot(output,d)
        else:d=capture(a.sid,a.duration,output,a.retention)
    finally:lock.unlink(missing_ok=True)
    print(d["kind"],d["status"],d["metrics"],d["error"])
    return 1 if d["status"] in ("failed","no_packets") or not d["t"] else 0
if __name__=="__main__":raise SystemExit(main())

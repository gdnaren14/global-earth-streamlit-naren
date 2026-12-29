"""Refresh archive or model snapshots, retaining previous successful files on source failure."""
import sys,argparse,json,hashlib,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from live_engine.coastal_v10e import providers as p
def write(path,obj):
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(obj,indent=2,allow_nan=False));os.replace(tmp,path)
def run(archive=False):
    folder=p.DATA/("archive" if archive else "latest");folder.mkdir(parents=True,exist_ok=True)
    manifest=folder/"manifest.json";hashes=json.loads(manifest.read_text()) if manifest.exists() else {};status={}
    for k,fn in p.jobs(archive).items():
        path=folder/(k+".json")
        try:
            obj=fn();write(path,obj);hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
            status[k]={"status":"OK","points":len(obj["series"]),"records":sum(len(x["time_utc"]) for x in obj["series"])}
        except Exception as ex:status[k]={"status":"FAILED; prior file preserved","error":str(ex)}
        write(manifest,hashes)
    write(folder/"refresh_status.json",{"checked_utc":p.now(),"jobs":status})
    print(json.dumps(status,indent=2),flush=True);return all(v["status"]=="OK" for v in status.values())
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--archive",action="store_true");sys.exit(0 if run(a.parse_args().archive) else 1)

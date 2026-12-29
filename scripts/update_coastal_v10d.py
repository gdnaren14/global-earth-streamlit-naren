"""Refresh public CMR metadata; preserve valid last snapshots on failure."""
import sys,json,hashlib,os,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from live_engine.coastal_v10d import providers as p
JOBS=dict(sar_catalogue="Sentinel-1 water extent",optical_catalogue="Optical water extent",swot_rivers="SWOT rivers",swot_lakes="SWOT lakes")
def write(path,obj):
    temp=path.with_suffix(".tmp");temp.write_text(json.dumps(obj,indent=2,allow_nan=False));os.replace(temp,path)
def run(archive=False,annual=False):
    folder=p.DATA/("archive" if archive else "latest");folder.mkdir(parents=True,exist_ok=True)
    manifest=folder/"manifest.json";hashes=json.loads(manifest.read_text()) if manifest.exists() else {}
    status={}
    job={k:(lambda v=v:p.catalogue(v)) for k,v in JOBS.items()}
    if annual:job["annual_rainfall"]=lambda:p.rain(list(p.SITES),"2025-01-01","2025-12-31")
    for k,fn in job.items():
        path=folder/(k+".json")
        try:
            obj=fn();write(path,obj);hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest();status[k]={"status":"OK","records":len(obj.get("entries",obj.get("series",[])))}
        except Exception as e:status[k]={"status":"FAILED; no replacement","error":str(e)}
        write(manifest,hashes)
    write(folder/"refresh_status.json",{"checked_utc":p.now(),"jobs":status})
    print(json.dumps(status,indent=2));return all(x["status"]=="OK" for x in status.values())
if __name__=="__main__":
    arg=argparse.ArgumentParser();arg.add_argument("--archive",action="store_true");arg.add_argument("--annual",action="store_true");a=arg.parse_args();sys.exit(0 if run(a.archive,a.annual) else 1)

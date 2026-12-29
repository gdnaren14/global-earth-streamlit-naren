"""Refresh selected provider outputs only; retain last good snapshot on failure."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json,hashlib
from live_engine.coastal_v10c import providers as p
from live_engine.coastal_v10b.engine import water_level
def marine():
    s=water_level(12.91,74.4);s["label"]="Arabian Sea off Mangaluru"
    return {"source":"Open-Meteo Marine combined sea level, not surge-only","retrieved":p.utcnow().isoformat(),"series":[s]}
def main():
    d=p.DATA/"latest";d.mkdir(exist_ok=True);ok=0
    funcs={"discharge":lambda:p.discharge([(n,*p.SITES[n]) for n in p.DEFAULT],7,7),
           "ensemble":lambda:p.discharge([("Amazon near Manaus",*p.SITES["Amazon near Manaus"])],7,0,True),"surge":marine}
    for name,fn in funcs.items():
        try:
            obj=fn()
            if not any(q["series"][v] and any(x is not None for x in q["series"][v]) for q in obj["series"] for v in q["series"]):raise ValueError("No valid provider values")
            temp=d/(name+".tmp");temp.write_text(json.dumps(obj,indent=2,allow_nan=False));temp.replace(d/(name+".json"))
            print(name,"PASS",obj["retrieved"]);ok+=1
        except Exception as ex:print(name,"FAILED; previous data retained",ex)
    manifest={q.name:hashlib.sha256(q.read_bytes()).hexdigest() for q in sorted(d.glob("*.json")) if q.name!="manifest.json"}
    temp=d/"manifest.tmp";temp.write_text(json.dumps(manifest,indent=2));temp.replace(d/"manifest.json")
    if ok==0:raise SystemExit(1)
if __name__=="__main__":main()

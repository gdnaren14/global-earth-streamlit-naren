from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os, tempfile
from urllib.request import Request, urlopen
from .engine import parse_tracks, Land, time_utc

BASE="https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/"
SOURCES={"active":BASE+"ibtracs.ACTIVE.list.v04r01.csv","recent":BASE+"ibtracs.last3years.list.v04r01.csv"}
LAND_URL="https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson"

def fetch(url, max_bytes):
    with urlopen(Request(url,headers={"User-Agent":"EarthDigitalTwin-LIVE-V1.9A"}),timeout=60) as r:
        data=r.read(max_bytes+1)
    if len(data)>max_bytes: raise ValueError("Provider response exceeds size limit")
    return data

def atomic(path, data):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".tmp_")
    try:
        with os.fdopen(fd,"wb") as f: f.write(data)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def save_bundle(root,name,data,url):
    # Validate before changing prior files. Hash mismatch is reported if writes are interrupted.
    root=Path(root)
    if name=="land":
        Land(json.loads(data)); filename="land.geojson"
        count=None; last=None
    else:
        tracks,rejected=parse_tracks(data.decode("utf-8-sig"))
        if not tracks and (name!="active" or rejected): raise ValueError("Invalid or empty archive")
        count=len(tracks);last=max((f.time for t in tracks.values() for f in t),default=None)
        filename=name+".csv"
    m={"source":url,"retrieved_utc":datetime.now(timezone.utc).isoformat(),
       "sha256":hashlib.sha256(data).hexdigest(),"track_count":count,
       "last_fix_utc":last.isoformat() if last else None}
    atomic(root/filename,data);atomic(root/(name+".json"),json.dumps(m,indent=2).encode())
    return m

def load_bundle(root,name):
    path=Path(root);filename="land.geojson" if name=="land" else name+".csv"
    m=json.loads((path/(name+".json")).read_text())
    b=(path/filename).read_bytes()
    if hashlib.sha256(b).hexdigest()!=m["sha256"]: raise ValueError("Snapshot checksum mismatch")
    time_utc(m["retrieved_utc"])
    return b,m

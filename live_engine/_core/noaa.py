"""NOAA AWS GRIB2 selective downloader using published wgrib2 inventory offsets."""
from datetime import datetime,timezone,timedelta
from dataclasses import dataclass
from pathlib import Path
import os, re, tempfile, urllib.request, urllib.error
from .grid import sha256

BASE="https://noaa-gfs-bdp-pds.s3.amazonaws.com"
SELECT={"atmos":{("UGRD","10 m above ground"),("VGRD","10 m above ground"),
                 ("TMP","2 m above ground")}, "extras":{("PRATE","surface"),("TCDC","entire atmosphere"),("PRMSL","mean sea level")}, "wave":{("HTSGW","surface")}}
MAX_BYTES=50*1024*1024

def cycle_parse(value):
    d=datetime.strptime(value,"%Y%m%d%H").replace(tzinfo=timezone.utc)
    if d.hour not in (0,6,12,18):raise ValueError("NOAA cycle hour must be 00, 06, 12 or 18 UTC")
    return d

def latest_candidates(now=None,count=4):
    d=(now or datetime.now(timezone.utc))-timedelta(hours=5)
    d=d.replace(hour=d.hour//6*6,minute=0,second=0,microsecond=0)
    return [(d-timedelta(hours=6*i)).strftime("%Y%m%d%H") for i in range(count)]

def object_url(cycle,lead,product):
    cycle_parse(cycle)
    if not isinstance(lead,int) or not 0<=lead<=120:raise ValueError("V1.0B supports lead 0–120 h")
    if product not in SELECT:raise ValueError("Unknown NOAA product")
    d,h=cycle[:8],cycle[8:]
    if product in ("atmos","extras"):
        filename=f"gfs.t{h}z.pgrb2.0p25.f{lead:03d}"
        return f"{BASE}/gfs.{d}/{h}/atmos/{filename}"
    return f"{BASE}/gfs.{d}/{h}/wave/gridded/gfswave.t{h}z.global.0p25.f{lead:03d}.grib2"

@dataclass(frozen=True)
class Entry:
    offset:int
    end:int
    variable:str
    level:str

def parse_index(text,total):
    if total<=0:raise ValueError("Invalid object size")
    rows=[]
    for line in text.splitlines():
        if not line.strip():continue
        a=line.split(":")
        if len(a)<6 or not a[1].isdigit():raise ValueError("Unexpected GRIB inventory row")
        rows.append((int(a[1]),a[3],a[4]))
    if not rows or rows[0][0]!=0 or any(b[0]<=a[0] for a,b in zip(rows,rows[1:])) or rows[-1][0]>=total:
        raise ValueError("Invalid inventory offsets")
    return [Entry(start,(rows[i+1][0]-1 if i+1<len(rows) else total-1),v,l)
            for i,(start,v,l) in enumerate(rows)]

def select_entries(entries,product):
    selected=[]
    for var,level in sorted(SELECT[product]):
        matches=[e for e in entries if (e.variable,e.level)==(var,level)]
        if len(matches)!=1:raise ValueError(f"Expected exactly one {var}:{level}; got {len(matches)}")
        selected.append(matches[0])
    return sorted(selected,key=lambda e:e.offset)

def request(url,headers=None,method="GET"):
    req=urllib.request.Request(url,headers={"User-Agent":"GlobalEarthTwin/1.0B",**(headers or {})},method=method)
    return urllib.request.urlopen(req,timeout=60)

def download(cycle,lead,product,dest,opener=request,selector=None):
    url=object_url(cycle,lead,product)
    # limit index read and verify range headers before allocating
    with opener(url+".idx") as r:
        raw=r.read(5_000_001)
        if len(raw)>5_000_000:raise ValueError("Inventory too large")
    with opener(url,method="HEAD") as r:
        total=int(r.headers["Content-Length"])
        etag=r.headers.get("ETag")
    inventory=parse_index(raw.decode("utf-8"),total)
    entries=select_entries(inventory,product) if selector is None else selector(inventory,raw.decode("utf-8"))
    if not entries or any(e not in inventory for e in entries):raise ValueError("Invalid selected inventory entries")
    if sum(e.end-e.offset+1 for e in entries)>MAX_BYTES:raise ValueError("Selected range exceeds download budget")
    p=Path(dest);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent,suffix=".grib2");os.close(fd)
    try:
        with open(tmp,"wb") as out:
            for e in entries:
                h={"Range":f"bytes={e.offset}-{e.end}"}
                if etag:h["If-Match"]=etag
                with opener(url,headers=h) as r:
                    need=e.end-e.offset+1
                    if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {e.offset}-{e.end}/{total}":
                        raise ValueError("Server did not honor exact byte range")
                    b=r.read(need+1)
                    if len(b)!=need or b[:4]!=b"GRIB" or b[-4:]!=b"7777":
                        raise ValueError("Incomplete or non-GRIB2 message")
                    # GRIB2 total length is bytes 8:16
                    if len(b)<20 or b[7]!=2 or int.from_bytes(b[8:16],"big")!=len(b):
                        raise ValueError("Invalid GRIB2 message length/edition")
                    out.write(b)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return {"url":url,"raw_sha256":sha256(p),"size_bytes":p.stat().st_size}

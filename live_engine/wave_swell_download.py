"""NOAA AWS Wave GRIB2 inventory/range acquisition, bounded and retryable."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from pathlib import Path
import hashlib,os,re,time,urllib.request,urllib.error,tempfile

# The provider inventory distinguishes primary wave (PERPW/DIRPW) from separate swell partitions.
SPECS={
 ("HTSGW","surface"):"height",("PERPW","surface"):"primary_period",("DIRPW","surface"):"primary_direction",
 ("WVHGT","surface"):"wind_wave_height",("WVPER","surface"):"wind_wave_period",("WVDIR","surface"):"wind_wave_direction",
 **{(v,f"{i} in sequence"):f"swell{i}_{k}" for i in (1,2,3) for v,k in (("SWELL","height"),("SWPER","period"),("SWDIR","direction"))}
}
BASE="https://noaa-gfs-bdp-pds.s3.amazonaws.com"
def cycle_time(cycle):
    if not re.fullmatch(r"\d{10}",cycle):raise ValueError("Cycle must be YYYYMMDDHH")
    dt=datetime.strptime(cycle,"%Y%m%d%H").replace(tzinfo=timezone.utc)
    if dt.hour not in (0,6,12,18):raise ValueError("Cycle hour must be 00/06/12/18 UTC")
    return dt
def url(cycle,lead):
    cycle_time(cycle)
    if type(lead)!=int or not 0<=lead<=120 or lead%3:raise ValueError("Lead must be a 3-hour multiple, 0–120 hours")
    return f"{BASE}/gfs.{cycle[:8]}/{cycle[8:]}/wave/gridded/gfswave.t{cycle[8:]}z.global.0p25.f{lead:03d}.grib2"
def request(url,headers=None,method="GET"):
    req=urllib.request.Request(url,headers={"User-Agent":"GlobalEarthTwin/1.8A.5",**(headers or {})},method=method)
    for i in range(3):
        try:return urllib.request.urlopen(req,timeout=45)
        except (urllib.error.HTTPError,urllib.error.URLError,TimeoutError) as e:
            if i==2 or isinstance(e,urllib.error.HTTPError) and e.code not in (429,500,502,503,504):raise
            time.sleep(i+1)
def select(index,size):
    rows=[]
    for line in index.splitlines():
        a=line.split(":")
        if len(a)<6 or not a[1].isdigit():raise ValueError("Unexpected inventory line")
        rows.append((int(a[1]),a[3],a[4]))
    if not rows or rows[0][0]!=0 or rows[-1][0]>=size or any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):raise ValueError("Invalid offsets")
    out={}
    for i,(start,var,level) in enumerate(rows):
        k=SPECS.get((var,level))
        if k:
            if k in out:raise ValueError("Duplicate inventory field")
            out[k]=(start,rows[i+1][0]-1 if i+1<len(rows) else size-1)
    if set(out)!=set(SPECS.values()):raise ValueError("Missing required inventory fields: "+str(set(SPECS.values())-set(out)))
    if sum(b-a+1 for a,b in out.values())>35*1024*1024:raise ValueError("Download budget exceeded")
    return out

def download(cycle,lead,path,opener=request):
    u=url(cycle,lead)
    with opener(u+".idx") as r:
        b=r.read(1000001)
        if len(b)>1000000:raise ValueError("Oversize inventory")
    with opener(u,method="HEAD") as r:
        size=int(r.headers["Content-Length"]);etag=r.headers.get("ETag")
    ranges=select(b.decode(),size)
    def get(item):
        k,(a,b)=item;h={"Range":f"bytes={a}-{b}"}
        if etag:h["If-Match"]=etag
        for attempt in range(3):
            try:
                with opener(u,h) as r:
                    if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {a}-{b}/{size}":raise ValueError("Server did not return exact requested range")
                    expected=b-a+1;raw=r.read(expected+1)
                break
            except (TimeoutError,urllib.error.URLError) as e:
                if attempt==2:raise
                time.sleep(attempt+1)
        if len(raw)!=expected or len(raw)<20 or raw[:4]!=b"GRIB" or raw[-4:]!=b"7777" or raw[7]!=2 or int.from_bytes(raw[8:16],"big")!=expected:raise ValueError("Invalid GRIB2 record")
        return a,raw
    with ThreadPoolExecutor(max_workers=5) as pool:records=list(pool.map(get,ranges.items()))
    raw=b"".join(b for _,b in sorted(records));p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return {"source_url":u,"raw_sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"records":len(records),"etag":etag}

"""Content-addressed provider archives and bounded fixed-source retrieval."""
import hashlib,json,re,urllib.request,urllib.parse
from pathlib import Path
from datetime import datetime,timezone
from ._core.store import atomic_bytes
from .geophys_catalog import CATALOG,SWPC
from .geophys_sources import parse,utc

MAX_BYTES=18_000_000
TEC_PATH=re.compile(r"/products/glotec/geojson_2d_urt/glotec_icao_(\d{8}T\d{6}Z)\.geojson")

def sha(raw):return hashlib.sha256(raw).hexdigest()
def now():return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")

def manifest(root):
    p=Path(root)/"index.json"
    if not p.exists():return {"schema":1,"products":{}}
    x=json.loads(p.read_bytes())
    if x.get("schema")!=1 or not isinstance(x.get("products"),dict):raise ValueError("Invalid geophysical index")
    return x

def allowed_source(key,url,stamp=None):
    if key!="tec":return url in CATALOG[key].urls
    p=urllib.parse.urlsplit(url);m=TEC_PATH.fullmatch(p.path)
    if p.scheme!="https" or p.netloc!="services.swpc.noaa.gov" or p.query or p.fragment or not m:return False
    dt=datetime.strptime(m[1],"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return utc(dt.isoformat())==utc(stamp)

def put(root,key,raw,url,stamp=None,retrieved=None):
    if len(raw)>MAX_BYTES or not allowed_source(key,url,stamp):raise ValueError("Unexpected source or size")
    d=parse(key,raw,stamp)
    digest=sha(raw);f=f"{key}/{digest}.csv" if key=="relief" else f"{key}/{digest}.json"
    root=Path(root);m=manifest(root);p=CATALOG[key]
    old=m["products"].get(key)
    if old and key not in ("plates","relief"):
        current=datetime.fromisoformat(d.valid_time.replace("Z","+00:00"))
        before=datetime.fromisoformat(old["valid_time"].replace("Z","+00:00"))
        if current<before:raise ValueError("Provider timestamp regressed; retaining existing frame")
    meta={"key":key,"title":p.title,"source":p.source,"kind":p.kind,"source_url":url,
          "valid_time":d.valid_time,"retrieved_utc":utc(retrieved or now()),"sha256":digest,
          "bytes":len(raw),"file":f,"count":d.count,"details":d.details,"note":p.note}
    atomic_bytes(root/f,raw)
    m["products"][key]=meta
    atomic_bytes(root/"index.json",json.dumps(m,indent=2,allow_nan=False).encode())
    return meta

def validate_meta(key,m):
    p=CATALOG[key]
    if m["key"]!=key or m["kind"]!=p.kind or m["source"]!=p.source or m["title"]!=p.title or m["note"]!=p.note or not allowed_source(key,m["source_url"],m["valid_time"] if key=="tec" else None):
        raise ValueError("Manifest product or source mismatch")
    suffix="csv" if key=="relief" else "json"
    filename=f"{key}/{m['sha256']}.{suffix}"
    if not re.fullmatch(r"[0-9a-f]{64}",m["sha256"]) or m["file"]!=filename or not 0<m["bytes"]<=MAX_BYTES:
        raise ValueError("Invalid content addressed path or size")
    utc(m["retrieved_utc"])
    return filename

def decode_verified(key,raw,m):
    validate_meta(key,m)
    if len(raw)!=m["bytes"] or sha(raw)!=m["sha256"]:raise ValueError("Archive checksum mismatch")
    d=parse(key,raw,m["valid_time"] if key=="tec" else None)
    if d.valid_time!=m["valid_time"] or d.count!=m["count"] or d.details!=m["details"]:raise ValueError("Parsed metadata mismatch")
    return d,m

def get(root,key):
    root=Path(root).resolve();m=manifest(root)["products"][key]
    filename=validate_meta(key,m);p=(root/filename).resolve()
    if root not in p.parents or p.stat().st_size>MAX_BYTES:raise ValueError("Archive path or size")
    return decode_verified(key,p.read_bytes(),m)

class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        a,b=urllib.parse.urlsplit(req.full_url),urllib.parse.urlsplit(newurl)
        if b.scheme!="https" or a.netloc!=b.netloc:raise ValueError("Cross-host redirect refused")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url,timeout=30):
    req=urllib.request.Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/1.7 educational scientific viewer"})
    with urllib.request.build_opener(SameHostRedirect()).open(req,timeout=timeout) as r:
        raw=r.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Provider response exceeds size cap")
    return raw

def tec_catalogue(raw):
    x=json.loads(raw)
    if not isinstance(x,list) or not x:raise ValueError("Invalid GloTEC catalogue")
    frames={}
    for item in x:
        path=item["url"];stamp=utc(item["time_tag"])
        if not path.startswith("/"):raise ValueError("Expected server-relative GloTEC filename")
        url=SWPC+path
        if not allowed_source("tec",url,stamp):raise ValueError("GloTEC path/timestamp mismatch")
        frames[stamp]=url
    return sorted(frames.items())

def attempt(root,key):
    p=CATALOG[key]
    if key=="tec":
        listing=download(p.urls[0]);frames=tec_catalogue(listing)
        atomic_bytes(Path(root)/"tec_catalogue.json",listing)
        atomic_bytes(Path(root)/"tec_catalogue_sha256.txt",(sha(listing)+"\n").encode())
        stamp,url=frames[-1]
        raw=download(url)
        return put(root,key,raw,url,stamp)
    errs=[]
    for url in p.urls:
        try:
            raw=download(url)
            return put(root,key,raw,url)
        except Exception as e:errs.append(str(e))
    raise ValueError("; ".join(errs))

def refresh(root,keys):
    report={}
    for key in keys:
        try:
            meta=attempt(root,key)
            report[key]={"status":"ok","valid_time":meta["valid_time"],"count":meta["count"]}
        except Exception as e:
            report[key]={"status":"failed","error":str(e)[:500]}
    atomic_bytes(Path(root)/"last_refresh.json",json.dumps({"retrieved_utc":now(),"results":report},indent=2).encode())
    return report

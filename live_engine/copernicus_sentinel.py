"""Bounded Sentinel-2 regional browse imagery: one explicit acquisition, portable archive."""
import argparse, hashlib, io, json, math, os, re, tempfile, zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree as ET
from PIL import Image

TOKEN="https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
PROCESS="https://sh.dataspace.copernicus.eu/process/v1"
CRS="http://www.opengis.net/def/crs/OGC/1.3/CRS84"
MAX_BYTES=8*1024*1024
NS="http://www.opengis.net/kml/2.2"
SCRIPTS={
    "true_color":"""//VERSION=3
function setup(){return {input:["B04","B03","B02","dataMask"],output:{bands:4}};}
function evaluatePixel(s){return [2.5*s.B04,2.5*s.B03,2.5*s.B02,s.dataMask];}""",
    "ndvi":"""//VERSION=3
function setup(){return {input:["B04","B08","SCL","dataMask"],output:{bands:4}};}
function evaluatePixel(s){
  if(!s.dataMask || [0,1,3,8,9,10,11].includes(s.SCL) || s.B08+s.B04<=0) return [0,0,0,0];
  let v=Math.max(-1,Math.min(1,(s.B08-s.B04)/(s.B08+s.B04)));
  return v<0?[0.4,0.5,0.8,1]:[0.8*(1-v),0.35+0.55*v,0.2,1];
}"""
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def http(url,data=None,headers=None,limit=MAX_BYTES,method=None,requester=None):
    """No redirect, bounded response, no credential/error-body logging."""
    req=Request(url,data=data,headers=headers or {},method=method)
    try:
        opener=requester or build_opener(NoRedirect()).open
        with opener(req,timeout=90) as r:
            if r.status!=200:raise RuntimeError("Provider HTTP "+str(r.status))
            payload=r.read(limit+1)
    except HTTPError as e:raise RuntimeError(f"Provider HTTP {e.code}; check access, quota and request. No retry.") from None
    except (URLError,TimeoutError,OSError):raise RuntimeError("Provider connection failed; previous archive retained.") from None
    if len(payload)>limit:raise ValueError("Response exceeds configured byte limit")
    return payload

def stamp(t):
    if t.tzinfo is None:raise ValueError("UTC offset required")
    return t.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def iso(s):
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("UTC offset required")
    return t.astimezone(timezone.utc)
def spec(bbox,start,end,layer="true_color",size=512,cloud=30):
    if len(bbox)!=4 or not all(math.isfinite(x) for x in bbox):raise ValueError("Expected west south east north")
    w,s,e,n=bbox
    if not (-180<=w<e<=180 and -80<=s<n<=84 and e-w<=5 and n-s<=5):raise ValueError("Use a regional non-dateline box, <=5° in both axes, between -80° and 84° latitude")
    if layer not in SCRIPTS or type(size) is not int or not 128<=size<=1024 or type(cloud) is not int or not 0<=cloud<=100:
        raise ValueError("Invalid layer, resolution or cloud filter")
    a,b=iso(start),iso(end)
    if not timedelta(0)<b-a<=timedelta(days=30):raise ValueError("Date window must be between 0 and 30 days")
    return {"bbox":[float(x) for x in bbox],"from":stamp(a),"to":stamp(b),"layer":layer,"size":size,"max_cloud_coverage":cloud}

def request_body(meta):
    return {"input":{"bounds":{"properties":{"crs":CRS},"bbox":meta["bbox"]},
        "data":[{"type":"sentinel-2-l2a","dataFilter":{"timeRange":{"from":meta["from"],"to":meta["to"]},
                "maxCloudCoverage":meta["max_cloud_coverage"],"mosaickingOrder":"mostRecent"}}]},
        "output":{"width":meta["size"],"height":meta["size"],"responses":[{"identifier":"default","format":{"type":"image/png"}}]},
        "evalscript":SCRIPTS[meta["layer"]]}

def token(client,secret,transport=http):
    if not client or not secret:raise ValueError("Set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET in the acquisition host only")
    raw=transport(TOKEN,urlencode({"grant_type":"client_credentials","client_id":client,"client_secret":secret}).encode(),
                  {"Content-Type":"application/x-www-form-urlencoded"},limit=64*1024)
    try:
        t=json.loads(raw)["access_token"]
        if not isinstance(t,str) or not t or len(t)>16000 or any(c.isspace() for c in t):raise ValueError
    except (ValueError,TypeError,KeyError):raise RuntimeError("Invalid token response") from None
    return t

def image_check(raw,size):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError("Invalid image size")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!="PNG" or im.size!=(size,size):raise ValueError("Unexpected PNG dimensions or format")
        im.load()
        if im.mode!="RGBA":raise ValueError("Expected four-band RGBA PNG with data mask")
        h=im.getchannel("A").histogram()
        coverage=1-h[0]/(size*size)
        if coverage<=0:raise ValueError("No valid pixels in interval; previous archive retained")
        return coverage

def atomic(path,raw):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def validate(raw,m):
    s=spec(m["bbox"],m["from"],m["to"],m["layer"],m["size"],m["max_cloud_coverage"])
    if any(m[k]!=v for k,v in s.items()) or m.get("schema")!=1 or m.get("source")!="Copernicus Sentinel-2 L2A / Sentinel Hub":
        raise ValueError("Invalid metadata")
    if m.get("kind")!="provider_browse" or m.get("crs")!="CRS84":raise ValueError("Invalid source type")
    iso(m["retrieved_utc"])
    sha=hashlib.sha256(raw).hexdigest()
    if m["sha256"]!=sha or m["file"]!=f"rasters/sentinel2_{sha}.png":raise ValueError("Image checksum mismatch")
    if abs(image_check(raw,m["size"])-m["valid_fraction"])>1e-8:raise ValueError("Coverage mismatch")

def refresh(root,s,client,secret,transport=http):
    s=spec(s["bbox"],s["from"],s["to"],s["layer"],s["size"],s["max_cloud_coverage"])
    t=token(client,secret,transport)
    raw=transport(PROCESS,json.dumps(request_body(s)).encode(),{"Content-Type":"application/json","Authorization":"Bearer "+t,"Accept":"image/png"})
    coverage=image_check(raw,s["size"]);sha=hashlib.sha256(raw).hexdigest()
    m={**s,"schema":1,"kind":"provider_browse","source":"Copernicus Sentinel-2 L2A / Sentinel Hub","crs":"CRS84","retrieved_utc":stamp(datetime.now(timezone.utc)),
       "time_semantics":"Requested mosaic search interval, not a confirmed acquisition timestamp",
       "valid_fraction":coverage,"sha256":sha,"file":f"rasters/sentinel2_{sha}.png"}
    validate(raw,m)
    root=Path(root);atomic(root/m["file"],raw);atomic(root/"latest.json",json.dumps(m,indent=2,allow_nan=False).encode())
    return raw,m

def file_path(m):
    if not re.fullmatch(r"rasters/sentinel2_[0-9a-f]{64}\.png",m["file"]):raise ValueError("Unexpected raster filename")
    return m["file"]

def read(root):
    root=Path(root).resolve()
    p=root/"latest.json"
    if p.stat().st_size>65536:raise ValueError("Oversized manifest")
    m=json.loads(p.read_bytes());f=(root/file_path(m)).resolve()
    if root not in f.parents or f.stat().st_size>MAX_BYTES:raise ValueError("Invalid raster path or size")
    raw=f.read_bytes();validate(raw,m);return raw,m
def remote(url,transport=http):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment or not p.path.endswith("/latest.json"):raise ValueError("Expected administrator-controlled HTTPS latest.json URL")
    m=json.loads(transport(url,limit=65536));raw=transport(urljoin(url,file_path(m)));validate(raw,m);return raw,m

def attribution(m):
    years=sorted({m["from"][:4],m["to"][:4]})
    return "Contains modified Copernicus Sentinel data ("+"/".join(years)+"), processed by Sentinel Hub."

def kmz(raw,m):
    validate(raw,m);ET.register_namespace("",NS)
    def node(p,n,t=None):
        x=ET.SubElement(p,f"{{{NS}}}{n}")
        if t is not None:x.text=str(t)
        return x
    root=ET.Element(f"{{{NS}}}kml");d=node(root,"Document")
    node(d,"name","Sentinel-2 "+m["layer"])
    node(d,"description",f"{attribution(m)} Search interval {m['from']} to {m['to']}; mosaic, not guaranteed exact acquisition time; retrieved {m['retrieved_utc']}.")
    g=node(d,"GroundOverlay");node(g,"name",m["layer"]);node(node(g,"Icon"),"href","overlay.png")
    box=node(g,"LatLonBox");w,s,e,n=m["bbox"]
    for k,v in (("north",n),("south",s),("east",e),("west",w)):node(box,k,v)
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",ET.tostring(root,encoding="utf-8",xml_declaration=True));z.writestr("overlay.png",raw);z.writestr("metadata.json",json.dumps(m,indent=2))
    return b.getvalue()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    common=argparse.ArgumentParser(add_help=False);common.add_argument("--root",default="data/copernicus/sentinel2")
    r=sub.add_parser("refresh",parents=[common]);r.add_argument("--bbox",type=float,nargs=4,required=True,metavar=("WEST","SOUTH","EAST","NORTH"))
    r.add_argument("--days",type=int,default=7);r.add_argument("--end");r.add_argument("--layer",choices=list(SCRIPTS),default="true_color");r.add_argument("--size",type=int,default=512);r.add_argument("--cloud",type=int,default=30)
    e=sub.add_parser("export",parents=[common]);e.add_argument("--out",default="google_earth/copernicus/sentinel2.kmz")
    sub.add_parser("status",parents=[common])
    a=p.parse_args(argv)
    try:
        if a.cmd=="refresh":
            end=iso(a.end) if a.end else datetime.now(timezone.utc)
            if not 1<=a.days<=30:raise ValueError("Days must be 1–30")
            s=spec(a.bbox,stamp(end-timedelta(days=a.days)),stamp(end),a.layer,a.size,a.cloud)
            raw,m=refresh(a.root,s,os.environ.get("CDSE_CLIENT_ID"),os.environ.get("CDSE_CLIENT_SECRET"))
        else:raw,m=read(a.root)
        if a.cmd=="export":atomic(a.out,kmz(raw,m));print(a.out)
        else:print(json.dumps(m,indent=2))
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as e:p.exit(1,f"Error: {e}\n")
if __name__=="__main__":main()

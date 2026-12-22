"""Bounded USGS ShakeMap product reading, preserving units and provenance."""
from datetime import datetime
import io,json,re,zipfile
from urllib.parse import urlsplit,urlencode
from urllib.request import Request,urlopen
from xml.etree import ElementTree as ET
import numpy as np
from live_engine.seismic_v10a.core import UTC,iso,number
DETAIL="https://earthquake.usgs.gov/fdsnws/event/1/query"
HOST="earthquake.usgs.gov"
MAX=30_000_000
def usgs_url(url):
    u=urlsplit(url)
    if u.scheme!="https" or u.hostname!=HOST or u.username or u.password or u.port not in (None,443):raise ValueError("Only HTTPS USGS earthquake host permitted")
    return url
def get_bytes(url,cap=MAX):
    usgs_url(url)
    with urlopen(Request(url,headers={"User-Agent":"KarnatakaSeismicResearchDashboard/1.0"}),timeout=25) as r:
        usgs_url(r.geturl());blob=r.read(cap+1)
    if len(blob)>cap:raise ValueError("Response exceeds size limit")
    return blob
def event_url(eventid):
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,50}",eventid):raise ValueError("Invalid USGS event ID")
    return DETAIL+"?"+urlencode({"format":"geojson","eventid":eventid})
def choose_product(detail):
    ps=detail.get("properties",{}).get("products",{}).get("shakemap",[])
    ps=[p for p in ps if p.get("status")!="DELETE"]
    if not ps:return None
    # Highest preferred weight then newest update; do not silently substitute another product.
    p=max(ps,key=lambda z:(z.get("preferredWeight",0),z.get("updateTime",0)))
    content=p.get("contents",{})
    for k in ("download/grid.xml.zip","download/grid.xml"):
        if k in content and content[k].get("url"):
            usgs_url(content[k]["url"])
            return {"event_id":str(detail["id"]),"event_title":str(detail["properties"].get("title","")),
                    "provider":"USGS ComCat ShakeMap","product_source":str(p.get("source","")),
                    "product_code":str(p.get("code","")),"updated_utc":iso(datetime.fromtimestamp(number(p["updateTime"])/1000,UTC)),
                    "grid_url":content[k]["url"],"format":k}
    raise ValueError("Preferred ShakeMap does not provide supported grid XML")
def unzip_grid(blob):
    if len(blob)>MAX:raise ValueError("File too large")
    if blob[:2]!=b"PK":return blob
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        files=[i for i in z.infolist() if not i.is_dir() and i.filename.rsplit("/",1)[-1]=="grid.xml"]
        if len(files)!=1 or files[0].file_size>MAX:raise ValueError("Expected one bounded grid.xml")
        with z.open(files[0]) as f:out=f.read(MAX+1)
        if len(out)>MAX:raise ValueError("Expanded grid exceeds limit")
        return out
def parse_grid(blob):
    raw=unzip_grid(blob)
    # Accept UTF-8/ASCII only; block DTD/entity expansion.
    txt=raw.decode("utf-8-sig")
    if "<!DOCTYPE" in txt.upper() or "<!ENTITY" in txt.upper():raise ValueError("XML declarations not permitted")
    root=ET.fromstring(txt)
    def tag(e):return e.tag.rsplit("}",1)[-1]
    if tag(root)!="shakemap_grid":raise ValueError("Not a ShakeMap grid")
    fields=[(int(e.attrib["index"])-1,e.attrib["name"].upper(),e.attrib["units"].lower()) for e in root if tag(e)=="grid_field"]
    n=len(fields)
    if not fields or sorted(i for i,_,_ in fields)!=list(range(n)) or len(set(k for _,k,_ in fields))!=n:raise ValueError("Invalid field indices")
    spec=next((e for e in root if tag(e)=="grid_specification"),None)
    data=next((e for e in root if tag(e)=="grid_data"),None)
    if spec is None or data is None:raise ValueError("Missing spec/data")
    nlon,nlat=int(spec.attrib["nlon"]),int(spec.attrib["nlat"])
    if not 1<=nlon*nlat<=800_000 or nlon<1 or nlat<1:raise ValueError("Grid size unsupported")
    words=(data.text or "").split()
    if len(words)!=n*nlon*nlat:raise ValueError("Grid size mismatch")
    a=np.array(words,dtype=float).reshape(-1,n)
    lookup={k:(i,u) for i,k,u in fields}
    if not {"LON","LAT"}<=lookup.keys():raise ValueError("No coordinates")
    for k in ("LON","LAT"):
        if lookup[k][1] not in ("dd","deg","degrees","degree"):raise ValueError("Unsupported coordinate units")
    lon,lat=a[:,lookup["LON"][0]],a[:,lookup["LAT"][0]]
    if not np.isfinite(lon).all() or not np.isfinite(lat).all() or np.any(abs(lat)>90) or np.any(abs(lon)>180):raise ValueError("Invalid coordinates")
    allowed={"PGA":("pctg","%g"),"PGV":("cms","cm/s"),"MMI":("mmi","intensity")}
    values={}
    for k,units in allowed.items():
        if k in lookup:
            i,u=lookup[k]
            if u not in units:raise ValueError("Unsupported "+k+" units: "+u)
            v=a[:,i].copy()
            if np.any(np.isinf(v)):raise ValueError("Infinite grid value")
            # Negative sentinel values are treated as missing; zero PGA/PGV are valid.
            v[(v<0)|((v>12)&(k=="MMI"))]=np.nan
            values[k]={"unit":u,"data":v}
    if not values:raise ValueError("No supported shaking fields")
    return {"lon":lon,"lat":lat,"fields":values,"rows":len(lon),"nlon":nlon,"nlat":nlat,
            "grid_event_id":root.attrib.get("event_id",""),"shakemap_id":root.attrib.get("shakemap_id",""),
            "grid_version":root.attrib.get("shakemap_version",""),"process_timestamp":root.attrib.get("process_timestamp","")}
def fetch_event_grid(eventid):
    url=event_url(eventid);detail=json.loads(get_bytes(url,5_000_000))
    p=choose_product(detail)
    if p is None:return None,None
    grid=parse_grid(get_bytes(p["grid_url"]))
    p["retrieved_utc"]=iso(datetime.now(UTC));return p,grid
def sample_grid(grid,key,maximum=10000):
    if key not in grid["fields"] or not 1<=maximum<=100000:raise ValueError("Unknown field or invalid cap")
    v=grid["fields"][key]["data"];idx=np.flatnonzero(np.isfinite(v))
    if len(idx)>maximum:idx=idx[np.linspace(0,len(idx)-1,maximum,dtype=int)]
    return grid["lon"][idx],grid["lat"][idx],v[idx],grid["fields"][key]["unit"]

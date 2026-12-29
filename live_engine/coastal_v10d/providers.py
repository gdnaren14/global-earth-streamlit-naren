"""Public NASA catalogue and ERA5 point archive; measurement files require authorized access."""
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
import json,hashlib,math
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlparse
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/coastal_v10d"
NASA="https://cmr.earthdata.nasa.gov/search/granules.json"
ERA="https://archive-api.open-meteo.com/v1/archive"
COLLECTIONS={"Sentinel-1 water extent":"OPERA_L3_DSWX-S1_V1","Optical water extent":"OPERA_L3_DSWX-HLS_V1","SWOT rivers":"SWOT_L2_HR_RiverSP_D","SWOT lakes":"SWOT_L2_HR_LakeSP_D"}
SITES={"Mangaluru":(12.87,74.98),"Karwar":(14.86,74.15),"Honnavar":(14.27,74.47),"Sakleshpur":(12.94,75.78),"Chikkamagaluru":(13.32,75.77),"Hassan":(13.00,76.10)}
BBOX=(73.5,11.5,78.5,15.5)
def now():return datetime.now(timezone.utc).isoformat()
def request(url):
    with urlopen(Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/COASTAL-V1.0D","Accept":"application/json"}),timeout=25) as f:
        raw=f.read(5_000_001)
    if len(raw)>5_000_000:raise ValueError("Provider response exceeds 5 MB")
    return json.loads(raw)
def catalogue(kind,bbox=BBOX,limit=12,start=None,end=None):
    if kind not in COLLECTIONS or not 1<=limit<=50:raise ValueError("Invalid collection/limit")
    w,s,e,n=map(float,bbox)
    if not (-180<=w<e<=180 and -90<=s<n<=90):raise ValueError("Invalid bounding box")
    params={"short_name":COLLECTIONS[kind],"bounding_box":",".join(map(str,(w,s,e,n))),"page_size":limit,"sort_key":"-start_date"}
    if start is not None or end is not None:
        a,b=date.fromisoformat(str(start)),date.fromisoformat(str(end))
        if b<a or (b-a).days>366:raise ValueError("Invalid catalogue interval")
        params["temporal"]=f"{a}T00:00:00Z,{b}T23:59:59Z"
    url=NASA+"?"+urlencode(params);raw=request(url)
    entries=raw.get("feed",{}).get("entry")
    if not isinstance(entries,list) or len(entries)>limit:raise ValueError("Invalid CMR response")
    rows=[]
    for g in entries:
        ident=g.get("producer_granule_id") or g.get("title")
        if not isinstance(ident,str) or not ident:raise ValueError("Missing granule identifier")
        links=[]
        for link in g.get("links",[]):
            href=link.get("href","");u=urlparse(href)
            if u.scheme=="https" and u.hostname and not u.username and not u.password and len(href)<1000 and not link.get("inherited"):
                # Store provider links as metadata; never follow arbitrary URLs.
                links.append(href)
        rows.append({"granule_id":ident,"concept_id":g.get("id",""),"collection":COLLECTIONS[kind],"start_utc":g.get("time_start"),"end_utc":g.get("time_end"),"links":list(dict.fromkeys(links))[:20]})
    return {"source":url,"retrieved_utc":now(),"kind":"catalogue metadata only; tile/granule overlap does not establish water at a site","region_bbox":[w,s,e,n],"collection":COLLECTIONS[kind],"entries":rows}
def rain(sites,start,end):
    a,b=date.fromisoformat(str(start)),date.fromisoformat(str(end))
    if not 1<=len(sites)<=6 or not set(sites)<=set(SITES) or b<a or (b-a).days>365 or b>date.today()-timedelta(days=7):raise ValueError("1–6 sites, 366 days max, archive end >=7 days ago")
    y,x=zip(*(SITES[k] for k in sites))
    url=ERA+"?"+urlencode(dict(latitude=",".join(map(str,y)),longitude=",".join(map(str,x)),daily="precipitation_sum",start_date=str(a),end_date=str(b),models="era5",timezone="GMT"))
    raw=request(url);items=raw if isinstance(raw,list) else [raw]
    if len(items)!=len(sites):raise ValueError("Location count mismatch")
    series=[]
    for k,g in zip(sites,items):
        if g.get("daily_units",{}).get("precipitation_sum")!="mm" or g.get("utc_offset_seconds",0)!=0:raise ValueError("Unexpected rainfall units/time zone")
        t=g["daily"]["time"];v=g["daily"]["precipitation_sum"]
        if t!=[(a+timedelta(days=i)).isoformat() for i in range((b-a).days+1)] or len(t)!=len(v):raise ValueError("Missing or incorrect daily time axis")
        if any(z is not None and (not isinstance(z,(int,float)) or isinstance(z,bool) or not math.isfinite(z) or z<0) for z in v):raise ValueError("Invalid rainfall value")
        gy,gx=float(g["latitude"]),float(g["longitude"])
        if not -90<=gy<=90 or not -180<=gx<=180:raise ValueError("Invalid returned grid coordinates")
        series.append(dict(site=k,requested=list(SITES[k]),grid=[gy,gx],date_utc=t,precipitation_mm=v))
    return {"source":url,"retrieved_utc":now(),"kind":"ERA5 reanalysis model point samples; not gauge or basin mean","series":series}
def read_snapshot(name):
    if name not in {"sar_catalogue","optical_catalogue","swot_rivers","swot_lakes","annual_rainfall"}:raise ValueError("Unknown snapshot")
    for folder in ("latest","archive"):
        p=DATA/folder/(name+".json")
        if not p.exists():continue
        raw=p.read_bytes()
        if folder=="latest":
            digest=json.loads((p.parent/"manifest.json").read_text()).get(p.name)
            if digest!=hashlib.sha256(raw).hexdigest():raise ValueError("Snapshot checksum mismatch")
        return json.loads(raw),folder
    raise ValueError("No saved provider result; fetch source")
def rainfall_archive():
    try:return read_snapshot("annual_rainfall")
    except ValueError as exc:
        if "No saved provider result" not in str(exc):raise
    old=json.loads((DATA/"archive/rainfall_week.json").read_text())
    return {"kind":"ERA5 model points, prior bundled week only","source":old["source"],"retrieved_utc":old["retrieved"],"series":[dict(site=z["label"],grid=z["grid"],requested=z["requested"],date_utc=z["times"],precipitation_mm=z["series"]["precipitation_sum"]) for z in old["series"]]},"archive"

def flood_image(day,bbox):
    """Actual NASA rendered imagery; transparent/blank pixels are not dry."""
    import io
    from PIL import Image
    day=date.fromisoformat(str(day))
    if day>datetime.now(timezone.utc).date():raise ValueError("Future imagery date")
    w,s,e,n=map(float,bbox)
    if not (-180<=w<e<=180 and -90<=s<n<=90):raise ValueError("Invalid region")
    url="https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?"+urlencode(dict(SERVICE="WMS",VERSION="1.1.1",REQUEST="GetMap",LAYERS="VIIRS_Combined_Flood_3-Day",STYLES="",SRS="EPSG:4326",BBOX=",".join(map(str,(w,s,e,n))),WIDTH=700,HEIGHT=500,FORMAT="image/png",TIME=str(day),TRANSPARENT="TRUE"))
    with urlopen(Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/COASTAL-V1.0D"}),timeout=35) as f:raw=f.read(5_000_001)
    if len(raw)>5_000_000:raise ValueError("Image exceeds 5 MB")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!="PNG" or im.size!=(700,500):raise ValueError("Unexpected WMS result")
        im.verify()
    return raw,{"source":url,"date":str(day),"bbox":[w,s,e,n],"retrieved_utc":now(),"kind":"NASA GIBS VIIRS rendered imagery; no numerical flood extent"}

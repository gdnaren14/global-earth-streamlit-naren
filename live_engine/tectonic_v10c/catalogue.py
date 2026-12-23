"""Public CDSE STAC metadata client, never a Sentinel interferogram processor."""
import json,urllib.parse,re
from datetime import date,datetime,timezone
from live_engine.tectonic_v10b.providers import get_bytes
BASE="https://stac.dataspace.copernicus.eu/v1"
HOST={"stac.dataspace.copernicus.eu"}
def request(path,params=None):
    if path not in ("/collections","/search"):raise ValueError("Invalid catalogue operation")
    url=BASE+path+("?" +urllib.parse.urlencode(params) if params else "")
    return json.loads(get_bytes(url,HOST))
def collections(kind="sar"):
    query={"sar":"sentinel-1","dem":"copdem"}[kind]
    obj=request("/collections",{"q":query})
    vals=[]
    for c in obj.get("collections",[]):
        id=str(c.get("id",""));title=str(c.get("title",""))
        if id and re.fullmatch(r"[A-Za-z0-9_.-]{1,120}",id):
            if (kind=="sar" and "sentinel-1" in (id+" "+title).lower()) or (kind=="dem" and any(s in (id+" "+title).lower() for s in ("copdem","cop-dem","copernicus dem","cop-dem"))):
                vals.append(dict(id=id,title=title))
    return vals
def search(collection,bbox,start=None,end=None,limit=50):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}",collection):raise ValueError("Invalid collection ID")
    w,s,e,n=map(float,bbox)
    if not(-180<=w<e<=180 and -90<=s<n<=90):raise ValueError("Invalid WGS84 extent")
    if not 1<=limit<=100:raise ValueError("Maximum 100 items")
    params=dict(collections=collection,bbox=",".join(str(x) for x in [w,s,e,n]),limit=limit)
    if start is not None or end is not None:
        a=date.fromisoformat(str(start));b=date.fromisoformat(str(end))
        if a>b or (b-a).days>365:raise ValueError("Date interval must be ordered and ≤365 days")
        params["datetime"]=f"{a.isoformat()}T00:00:00Z/{b.isoformat()}T23:59:59Z"
    obj=request("/search",params)
    if obj.get("type")!="FeatureCollection":raise ValueError("Unexpected STAC response")
    rows=[];features=[]
    for f in obj.get("features",[])[:limit]:
        p=f.get("properties") or {};g=f.get("geometry")
        row=dict(id=str(f.get("id","")),collection=str(f.get("collection",collection)),datetime=p.get("datetime") or p.get("start_datetime"),platform=p.get("platform"),orbit_state=p.get("sat:orbit_state"),relative_orbit=p.get("sat:relative_orbit"),mode=p.get("sar:instrument_mode"),polarizations=str(p.get("sar:polarizations","")),product_type=p.get("product:type"))
        rows.append(row)
        if g and g.get("type") in ("Polygon","MultiPolygon"):
            from live_engine.tectonic_v10b.gis import normalize,GISInputError
            try:features.extend(normalize({"type":"FeatureCollection","features":[{"type":"Feature","properties":row,"geometry":g}]},"geology")["features"])
            except (GISInputError,TypeError,ValueError):pass
    return dict(rows=rows,features=features,retrieved=datetime.now(timezone.utc).isoformat(),more=any(l.get("rel")=="next" for l in obj.get("links",[])),collection=collection)

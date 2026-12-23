"""Provider clients; authenticated connector is a configurable adapter, not an NCS API guess."""
import csv,io,json,os,re,math,urllib.request,urllib.parse,urllib.error
from datetime import datetime,timezone,timedelta
from .gis import normalize,finite,xy
MAX=20_000_000
FDSN="https://service.earthscope.org/fdsnws/station/1/query"
DETAIL="https://earthquake.usgs.gov/fdsnws/event/1/query"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def get_bytes(url,allowed,token=None):
    p=urllib.parse.urlsplit(url)
    if p.scheme!="https" or p.hostname not in allowed or p.username or p.password or p.port not in (None,443):raise ValueError("Endpoint must be HTTPS on configured provider host, with no embedded credentials")
    headers={"User-Agent":"GlobalEarthDigitalTwin/TECTONIC-V1.0B","Accept":"application/json,text/plain,text/csv"}
    if token:headers["Authorization"]="Bearer "+token
    # No redirects: protects credentials and host allowlist.
    req=urllib.request.Request(url,headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as r:
        data=r.read(MAX+1)
    if len(data)>MAX:raise ValueError("Provider response exceeds size limit")
    return data
def now_utc():return datetime.now(timezone.utc)
def parse_time(v):
    t=datetime.fromisoformat(str(v).replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("Timezone offset required")
    return t.astimezone(timezone.utc).isoformat()
def parse_events(raw,provenance):
    """Operator-supplied normalized CSV, source/authorization not independently verified."""
    if len(raw)>MAX:raise ValueError("CSV exceeds size limit")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required={"event_id","time","latitude","longitude","depth_km","magnitude"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):raise ValueError("Missing required normalized catalogue fields")
    out=[];ids=set()
    for i,row in enumerate(reader,2):
        if i>20002:raise ValueError("Maximum 20,000 rows")
        try:
            id=str(row["event_id"] or "").strip();t=parse_time(row["time"]);lon,lat=xy([row["longitude"],row["latitude"]])
            dep=float(row["depth_km"]);mag=float(row["magnitude"])
            if not id or id in ids or not finite(dep) or not finite(mag):raise ValueError
        except (ValueError,TypeError) as ex:raise ValueError(f"Invalid or duplicate event record at CSV row {i}") from ex
        ids.add(id)
        out.append(dict(id=id,source=provenance,title=(row.get("place") or id)[:200],time=t,lat=lat,lon=lon,depth=dep,mag=mag,mag_type=row.get("magnitude_type") or None,status=row.get("status") or None))
    return sorted(out,key=lambda e:e["time"],reverse=True)
def authorized_catalogue():
    url=os.getenv("NCS_AUTHORIZED_CATALOG_URL","").strip();token=os.getenv("NCS_AUTHORIZED_TOKEN","").strip()
    if os.getenv("TECTONIC_PRIVATE_CATALOG_ENABLED")!="1":raise ValueError("Authorized connector disabled; use only an access-controlled private deployment")
    if not url or not token:raise ValueError("Authorized connector is not configured")
    # Endpoint is configured only by server operator; no UI supplied URL.
    host=urllib.parse.urlsplit(url).hostname
    raw=get_bytes(url,{host},token)
    return dict(events=parse_events(raw,"Authorized operator-configured catalogue"),retrieved=now_utc().isoformat())
def station_metadata(now=None):
    now=now or now_utc()
    query=urllib.parse.urlencode(dict(format="text",level="station",minlatitude=11,maxlatitude=19,minlongitude=73,maxlongitude=79,starttime=(now-timedelta(days=1)).isoformat(timespec="seconds"),endtime=now.isoformat(timespec="seconds")))
    try:raw=get_bytes(FDSN+"?"+query,{"service.earthscope.org"})
    except urllib.error.HTTPError as ex:
        if ex.code==204 or ex.code==404:raise ValueError("Station service returned no data or endpoint unavailable") from ex
        raise
    return dict(stations=parse_stations(raw,now),retrieved=now_utc().isoformat())
def parse_stations(raw,now):
    lines=raw.decode("utf-8-sig").splitlines();out=[]
    for line in lines:
        if not line or line.startswith("#"):continue
        f=line.split("|")
        if len(f)<8:raise ValueError("Unexpected FDSN station text schema")
        net,sta,lat,lon,elev,site,start,end=f[:8]
        x,y=xy([lon,lat])
        if not finite(elev):raise ValueError("Invalid station elevation")
        def epoch(v):
            if not v:return None
            t=datetime.fromisoformat(v.replace("Z","+00:00"));return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)
        s,z=epoch(start),epoch(end)
        active=(s is None or s<=now) and (z is None or now<=z)
        out.append(dict(network=net,station=sta,name=f"{net}.{sta}",site=site,lat=y,lon=x,elevation_m=float(elev),metadata_start=start,metadata_end=end,metadata_epoch="covers query time" if active else "historical / future",telemetry="Unknown — metadata only"))
    return out
def heartbeat(raw,now,threshold=300):
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not {"network","station","last_received_utc"}.issubset(reader.fieldnames or []):raise ValueError("Missing heartbeat fields")
    rows=[]
    for r in reader:
        t=datetime.fromisoformat(parse_time(r["last_received_utc"]));age=(now-t).total_seconds()
        status="invalid future timestamp" if age<0 else "recent sample" if age<=threshold else "stale sample"
        rows.append({"station":r["network"]+"."+r["station"],"last_received_utc":t.isoformat(),"age_s":round(age,1),"sample_status":status})
    return rows
def choose_shakemap(detail):
    products=detail.get("properties",{}).get("products",{}).get("shakemap",[])
    products=[p for p in products if p.get("status","").upper()!="DELETE"]
    def key(p):return (float(p.get("preferredWeight",0)),float(p.get("updateTime",0)))
    for p in sorted(products,key=key,reverse=True):
        contents=p.get("contents",{})
        for name in ("download/cont_mmi.json","download/cont_mi.json","cont_mmi.json","cont_mi.json"):
            if name in contents:
                return p,contents[name].get("url")
    raise ValueError("No MMI contour product is available for this event")
def intensity_values(layer):
    features=[]
    for f in layer["features"]:
        p=f["properties"];val=p.get("value",p.get("mmi"))
        if not finite(val) or not 0<=float(val)<=12:continue
        features.append(dict(f,properties=dict(p,mmi=float(val))))
    if not features:raise ValueError("No recognizable MMI values in contour data")
    return {"type":"FeatureCollection","features":features}
def fetch_intensity(event_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",event_id):raise ValueError("Invalid USGS event ID")
    url=DETAIL+"?"+urllib.parse.urlencode({"format":"geojson","eventid":event_id})
    detail=json.loads(get_bytes(url,{"earthquake.usgs.gov"}))
    if detail.get("type")!="Feature":raise ValueError("Expected single USGS event detail")
    product,content=choose_shakemap(detail)
    if not content:raise ValueError("Missing contour URL")
    layer=intensity_values(normalize(json.loads(get_bytes(content,{"earthquake.usgs.gov"})),"intensity"))
    return dict(layer=layer,event_id=event_id,product_source=product.get("source"),product_update_ms=product.get("updateTime"),retrieved=now_utc().isoformat(),detail_url=url)

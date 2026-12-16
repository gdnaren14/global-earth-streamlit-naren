"""Strict parsing for provider payloads. No network I/O on import."""
from dataclasses import dataclass
from datetime import datetime,timezone
import csv,io,json,math,re
import numpy as np

@dataclass
class Grid:
    lat: np.ndarray
    lon: np.ndarray
    values: np.ndarray
    unit: str

    def validate(self):
        la,lo,v=np.asarray(self.lat),np.asarray(self.lon),np.asarray(self.values)
        if la.ndim!=1 or lo.ndim!=1 or min(len(la),len(lo))<2 or v.shape!=(len(la),len(lo)):
            raise ValueError("Invalid regular grid dimensions")
        if not (np.isfinite(la).all() and np.isfinite(lo).all() and np.diff(la).min()>0 and np.diff(lo).min()>0):
            raise ValueError("Non-monotonic axes")
        if la.min()<-90 or la.max()>90 or lo.min()<-180 or lo.max()>=180 or np.isinf(v).any():
            raise ValueError("Grid coordinates or values out of range")
        if not np.allclose(np.diff(la),la[1]-la[0],atol=1e-5) or not np.allclose(np.diff(lo),lo[1]-lo[0],atol=1e-5):
            raise ValueError("Irregular axis spacing")
        if not np.isclose(len(lo)*(lo[1]-lo[0]),360,atol=1e-3):
            raise ValueError("Longitude grid must span full 360° with no duplicate seam")
        return self

@dataclass
class Dataset:
    data: object
    valid_time: str
    details: dict
    count: int

def utc(value):
    s=str(value).strip().replace(" ","T")
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None:d=d.replace(tzinfo=timezone.utc) # provider timestamps documented UTC
    return d.astimezone(timezone.utc).isoformat().replace("+00:00","Z")

def epoch_ms(value):
    return datetime.fromtimestamp(float(value)/1000,timezone.utc).isoformat().replace("+00:00","Z")

def scalar(x):
    if x is None or x=="" or isinstance(x,bool):return None
    try:n=float(x)
    except (TypeError,ValueError):return None
    return n if math.isfinite(n) else None

def coordinate(x,y):
    xx,yy=scalar(x),scalar(y)
    if xx is None or yy is None or not (-180<=xx<=180 and -90<=yy<=90):
        raise ValueError("Invalid geographic coordinates")
    return xx,yy

def collection(x):
    if not isinstance(x,dict) or x.get("type")!="FeatureCollection" or not isinstance(x.get("features"),list):
        raise ValueError("Expected GeoJSON FeatureCollection")
    return x["features"]

def earthquakes(x):
    fs=collection(x);meta=x["metadata"];rows=[];ids=set();skipped=0
    if len(fs)!=int(meta["count"]):raise ValueError("USGS count mismatch")
    for f in fs:
        p=f["properties"]
        if p.get("type")!="earthquake":skipped+=1;continue
        if f["geometry"]["type"]!="Point":raise ValueError("Invalid earthquake geometry")
        lon,lat,depth=f["geometry"]["coordinates"][:3]
        lon,lat=coordinate(lon,lat);depth=scalar(depth);mag=scalar(p.get("mag"))
        id=str(f["id"])
        if id in ids or depth is None:raise ValueError("Duplicate or invalid event")
        ids.add(id)
        rows.append(dict(id=id,lon=lon,lat=lat,depth_km=depth,magnitude=mag,
                         time=epoch_ms(p["time"]),place=str(p.get("place") or ""),status=p.get("status")))
    rows.sort(key=lambda r:datetime.fromisoformat(r["time"].replace("Z","+00:00")))
    stamp=epoch_ms(meta["generated"])
    if any(datetime.fromisoformat(r["time"].replace("Z","+00:00"))>datetime.fromisoformat(stamp.replace("Z","+00:00")) for r in rows):raise ValueError("Event newer than feed timestamp")
    return Dataset(rows,stamp,{"window":"past 7 days","excluded_non_earthquakes":skipped,"reported_features":len(fs)},len(rows))

def plates(x):
    rows=[]
    for f in collection(x):
        g=f["geometry"];p=f["properties"]
        parts=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else None
        if not parts:raise ValueError("Expected line geometry")
        for line in parts:
            points=[coordinate(*c[:2]) for c in line]
            if len(points)<2:raise ValueError("Degenerate line")
            rows.append(dict(name=str(p.get("Name") or ""),type=str(p.get("Type") or ""),points=points))
    return Dataset(rows,"2003 reference model",{"features":len(x["features"]),"attribution":"Bird (2003), Hugo Ahlenius/Nordpil; ODC Attribution 1.0"},len(rows))

def volcanoes(x):
    fs=collection(x);rows=[];ids=set()
    if len(fs)!=int(x["numberReturned"]) or len(fs)!=int(x["numberMatched"]):
        raise ValueError("Incomplete WFS response (pagination or cap)")
    crs=x.get("crs",{}).get("properties",{}).get("name","")
    if "4326" not in crs:raise ValueError("Expected EPSG:4326")
    for f in fs:
        g,p=f["geometry"],f["properties"]
        if g["type"]!="Point":raise ValueError("Expected volcano point")
        lon,lat=coordinate(*g["coordinates"][:2])
        if abs(lon-float(p["Longitude"]))>1e-3 or abs(lat-float(p["Latitude"]))>1e-3:
            raise ValueError("WFS axis/attribute mismatch")
        id=str(p["Volcano_Number"])
        if id in ids:raise ValueError("Duplicate volcano")
        ids.add(id)
        rows.append(dict(id=id,name=str(p["Volcano_Name"]),lon=lon,lat=lat,
                         elevation_m=scalar(p.get("Elevation")),last_eruption_year=scalar(p.get("Last_Eruption_Year")),
                         country=str(p.get("Country") or ""),type=str(p.get("Primary_Volcano_Type") or "")))
    return Dataset(rows,utc(x["timeStamp"]),{"timestamp_semantics":"WFS response timestamp, not eruption time","catalogue":"Holocene volcanoes"},len(rows))

def series(x,key):
    if not isinstance(x,list) or not x:raise ValueError("Expected nonempty time series")
    fields={"kp":("Kp",),"wind":("proton_speed","proton_density","proton_temperature"),"mag":("bt","bz_gsm")}[key]
    rows=[];seen=set()
    for p in x:
        if key!="kp" and p.get("active") is not True:continue
        stamp=utc(p["time_tag"])
        if stamp in seen:raise ValueError("Duplicate active timestamp")
        seen.add(stamp)
        vals={k:scalar(p.get(k)) for k in fields}
        if key=="kp" and (vals["Kp"] is None or not 0<=vals["Kp"]<=9):raise ValueError("Invalid Kp")
        for k in vals:
            if k!="bz_gsm" and vals[k] is not None and vals[k]<0:raise ValueError("Negative nonnegative quantity")
        if key!="kp":
            vals.update(source=str(p.get("source") or ""),overall_quality=p.get("overall_quality"))
        rows.append({"time":stamp,**vals})
    if not rows:raise ValueError("No active samples")
    rows.sort(key=lambda x:datetime.fromisoformat(x["time"].replace("Z","+00:00")))
    return Dataset(rows,rows[-1]["time"],{"fields":list(fields),"input_rows":len(x),"active_rows":len(rows)},len(rows))

def point_grid(points,unit,valid_range=None):
    """Rectilinear point samples; canonicalize 0..360 longitude; reject conflicts."""
    if not points:raise ValueError("Empty point grid")
    tr=[]
    for x,y,z in points:
        x,y=float(x),float(y)
        if not math.isfinite(x) or not math.isfinite(y) or not -180<=x<=360 or not -90<=y<=90:raise ValueError("Invalid grid point")
        lon=(x+180)%360-180; val=scalar(z)
        if val is not None and valid_range and not valid_range[0]<=val<=valid_range[1]:raise ValueError("Grid value outside expected range")
        tr.append((lon,y,val))
    lat=np.array(sorted(set(y for _,y,_ in tr)));lon=np.array(sorted(set(x for x,_,_ in tr)))
    if len(lat)*len(lon)>2000000:raise ValueError("Grid exceeds cell cap")
    v=np.full((len(lat),len(lon)),np.nan)
    xi={n:i for i,n in enumerate(lon)};yi={n:i for i,n in enumerate(lat)};seen={}
    for x,y,z in tr:
        pos=(yi[y],xi[x])
        if pos in seen:
            if seen[pos]!=z:raise ValueError("Duplicate grid sample disagreement")
            continue
        seen[pos]=z
        if z is not None:v[pos]=z
    return Grid(lat,lon,v,unit).validate()

def aurora(x):
    if x.get("Data Format")!="[Longitude, Latitude, Aurora]":raise ValueError("Unknown OVATION schema")
    g=point_grid(x["coordinates"],"OVATION value (0–100)",(0,100))
    if g.values.shape!=(181,360):raise ValueError("Unexpected OVATION grid")
    obs,fc=utc(x["Observation Time"]),utc(x["Forecast Time"])
    if fc<obs:raise ValueError("Forecast earlier than observation")
    return Dataset(g,fc,{"observation_time":obs,"forecast_time":fc,"shape":list(g.values.shape)},int(np.isfinite(g.values).sum()))

def relief(raw):
    r=csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    if next(r)!=["latitude","longitude","altitude"] or next(r)!=["degrees_north","degrees_east","m"]:
        raise ValueError("Unexpected ERDDAP CSV schema or units")
    pts=[]
    for la,lo,z in r:
        val=scalar(z)
        pts.append((float(lo),float(la),None if val==32767 else val))
    # ETOPO1 has both -180 and +180; use the -180 sample and discard duplicate seam.
    if len(pts)!=91*181:raise ValueError("Expected 91×181 sampled ETOPO nodes")
    pts=[p for p in pts if p[0]!=180]
    g=point_grid(pts,"m",(-12000,10000))
    if g.values.shape!=(91,180) or not np.allclose(g.lat,np.arange(-90,91,2)) or not np.allclose(g.lon,np.arange(-180,180,2)):
        raise ValueError("Unexpected ETOPO sample coordinates")
    return Dataset(g,"ETOPO1 reference (2009)",{"sampling":"2° node spacing, duplicate +180 discarded","shape":list(g.values.shape)},int(np.isfinite(g.values).sum()))

def tec(x,stamp):
    """Accept native point-feature TEC grid; reject unknown schema/values rather than infer units."""
    pts=[]
    for f in collection(x):
        g,p=f["geometry"],f["properties"]
        if g["type"]!="Point" or "tec" not in p:raise ValueError("Expected GloTEC point TEC properties")
        pts.append((*g["coordinates"][:2],p["tec"]))
    g=point_grid(pts,"TECU",(0,2000))
    return Dataset(g,utc(stamp),{"shape":list(g.values.shape),"timestamp_semantics":"GloTEC advertised frame"},int(np.isfinite(g.values).sum()))

def parse(key,raw,stamp=None):
    if key=="relief":return relief(raw)
    x=json.loads(raw)
    if key in ("earthquakes","plates","volcanoes","aurora"):return globals()[key](x)
    if key in ("kp","wind","mag"):return series(x,key)
    if key=="tec":return tec(x,stamp)
    raise KeyError(key)

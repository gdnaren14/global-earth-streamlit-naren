"""Validated GIS input and regional point-in-polygon utilities (WGS84 lon/lat).
Not a geometry repair, CRS reprojection, or official political boundary service.
"""
import json, math, re, xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict
MAX_BYTES=15_000_000
MAX_FEATURES=10000
MAX_VERTICES=400000
class GISInputError(ValueError):pass

def finite(x):
    try:return math.isfinite(float(x))
    except (TypeError,ValueError,OverflowError):return False
def xy(p):
    if not isinstance(p,(list,tuple)) or len(p)<2 or not all(finite(x) for x in p[:2]):raise GISInputError("Invalid coordinate")
    x,y=map(float,p[:2])
    if not -180<=x<=180 or not -90<=y<=90:raise GISInputError("Coordinates must be WGS84 longitude/latitude degrees")
    return [x,y]
def shape(kind,c,counter):
    def points(seq,rings=False):
        if not isinstance(seq,(list,tuple)):raise GISInputError("Invalid coordinate array")
        pts=[xy(p) for p in seq];counter[0]+=len(pts)
        if counter[0]>MAX_VERTICES:raise GISInputError("Too many vertices; simplify the source layer first")
        if len(pts)<(4 if rings else 2):raise GISInputError("Insufficient vertices")
        if rings:
            if pts[0]!=pts[-1]:raise GISInputError("Polygon ring is not closed")
            if abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(pts,pts[1:])))<1e-12:raise GISInputError("Degenerate ring")
        return pts
    if kind=="Point":
        counter[0]+=1;return xy(c)
    if kind=="LineString":return points(c)
    if kind=="MultiLineString":return [points(v) for v in c]
    if kind=="Polygon":
        if not c:raise GISInputError("Empty polygon")
        return [points(v,True) for v in c]
    if kind=="MultiPolygon":
        if not c:raise GISInputError("Empty multipolygon")
        return [shape("Polygon",v,counter) for v in c]
    raise GISInputError("Unsupported geometry: "+str(kind))
def normalize(obj,kind="any"):
    if not isinstance(obj,dict) or obj.get("type")!="FeatureCollection" or not isinstance(obj.get("features"),list):raise GISInputError("Expected a GeoJSON FeatureCollection")
    if obj.get("crs") is not None:raise GISInputError("Reproject to EPSG:4326 and export RFC 7946 GeoJSON without legacy crs")
    if len(obj["features"])>MAX_FEATURES:raise GISInputError("Feature count exceeds limit")
    allowed={"any":{"Point","LineString","MultiLineString","Polygon","MultiPolygon"},
             "district":{"Polygon","MultiPolygon"},
             "fault":{"LineString","MultiLineString"},
             "geology":{"Polygon","MultiPolygon"},
             "intensity":{"LineString","MultiLineString","Polygon","MultiPolygon"}}[kind]
    out=[];counter=[0]
    for i,f in enumerate(obj["features"]):
        if not isinstance(f,dict) or f.get("type")!="Feature":raise GISInputError(f"Feature {i} invalid")
        g=f.get("geometry") or {};t=g.get("type")
        if t not in allowed:raise GISInputError(f"Feature {i}: geometry {t} is incompatible with {kind}")
        try:c=shape(t,g.get("coordinates"),counter)
        except (TypeError,IndexError) as ex:raise GISInputError(f"Feature {i}: invalid coordinate structure") from ex
        props=f.get("properties") or {}
        if not isinstance(props,dict):raise GISInputError("Invalid properties")
        # keep scalar attributes only for safe bounded display
        p={str(k)[:160]:v if v is None or isinstance(v,(int,bool)) or isinstance(v,float) and finite(v) else str(v)[:500] for k,v in list(props.items())[:80]}
        out.append({"type":"Feature","geometry":{"type":t,"coordinates":c},"properties":p})
    return {"type":"FeatureCollection","features":out}
def parse_kml(raw):
    # No remote links, archives or external entities are handled.
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)",raw,re.I):raise GISInputError("DTD/entities not permitted")
    try:r=ET.fromstring(raw)
    except ET.ParseError as ex:raise GISInputError("Invalid KML") from ex
    def children(n,name):return [c for c in n if c.tag.split('}')[-1]==name]
    def descendants(n,name):return [c for c in n.iter() if c.tag.split('}')[-1]==name]
    def coords(n):
        els=descendants(n,"coordinates")
        if len(els)!=1:raise GISInputError("Invalid KML coordinate element")
        return [xy(s.split(",")) for s in (els[0].text or "").split()]
    def geometry(el):
        t=el.tag.split('}')[-1]
        if t=="Point":
            pts=coords(el)
            if len(pts)!=1:raise GISInputError("Invalid KML Point")
            return [(t,pts[0])]
        if t=="LineString":return [(t,coords(el))]
        if t=="Polygon":
            outer=children(el,"outerBoundaryIs")
            if len(outer)!=1:raise GISInputError("Invalid KML outer boundary")
            return [(t,[coords(outer[0])]+[coords(x) for x in children(el,"innerBoundaryIs")])]
        if t=="MultiGeometry":
            return [g for c in el for g in geometry(c)]
        return []
    features=[]
    for pm in descendants(r,"Placemark"):
        nm=children(pm,"name")
        props={"name":(nm[0].text or "") if nm else ""}
        for d in descendants(pm,"Data"):
            v=children(d,"value");props[d.get("name","")]=v[0].text if v else ""
        for el in descendants(pm,"SimpleData"):props[el.get("name","")]=el.text or ""
        for t,c in [g for el in pm for g in geometry(el)]:
            features.append({"type":"Feature","properties":props,"geometry":{"type":t,"coordinates":c}})
    return {"type":"FeatureCollection","features":features}
def read_layer(raw,name,kind):
    if len(raw)>MAX_BYTES:raise GISInputError("Layer exceeds 15 MB; simplify or split using GIS software")
    if name.lower().endswith(".kml"):
        # Require UTF-8 to prevent encoded DOCTYPE bypass.
        try:raw=raw.decode("utf-8-sig").encode("utf-8")
        except UnicodeError as ex:raise GISInputError("KML must use UTF-8") from ex
        obj=parse_kml(raw)
    elif name.lower().endswith((".geojson",".json")):
        try:obj=json.loads(raw.decode("utf-8-sig"))
        except (UnicodeError,json.JSONDecodeError) as ex:raise GISInputError("Invalid JSON") from ex
    else:raise GISInputError("Use GeoJSON or KML (not KMZ; extract doc.kml separately)")
    return normalize(obj,kind)
def polygons(geom):
    if geom["type"]=="Polygon":return [geom["coordinates"]]
    if geom["type"]=="MultiPolygon":return geom["coordinates"]
    return []
def ring_location(x,y,ring,tol=1e-10):
    inside=False
    for (a,b),(c,d) in zip(ring,ring[1:]):
        cross=(x-a)*(d-b)-(y-b)*(c-a)
        if abs(cross)<=tol*max(1,abs(c-a)+abs(d-b)) and min(a,c)-tol<=x<=max(a,c)+tol and min(b,d)-tol<=y<=max(b,d)+tol:return 0
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:inside=not inside
    return 1 if inside else -1
def polygon_location(x,y,p):
    outer=ring_location(x,y,p[0])
    if outer!=1:return outer
    for hole in p[1:]:
        h=ring_location(x,y,hole)
        if h==0:return 0
        if h==1:return -1
    return 1
def canonical(s):
    s=re.sub(r"[^a-z0-9]+","",str(s).casefold())
    aliases={"bangaloreurban":"bengaluruurban","bangalorerural":"bengalururural","bangaloresouth":"bengalurusouth","ramanagara":"bengalurusouth","ramanagar":"bengalurusouth","bengalurusouthformerlyramanagara":"bengalurusouth","chikmagalur":"chikkamagaluru","chikmagaluro":"chikkamagaluru","chikkamagalur":"chikkamagaluru","chikballapur":"chikkaballapur","chikballapura":"chikkaballapur","mysore":"mysuru","shimoga":"shivamogga","gulbarga":"kalaburagi","bijapur":"vijayapura","bellary":"ballari","belgaum":"belagavi","tumkur":"tumakuru","bagalkot":"bagalkote","yadgiri":"yadgir","chamrajnagar":"chamarajanagar","davanagere":"davanagere"}
    return aliases.get(s,s)
def index_polygons(layer,name_field):
    """Index regional polygons; non-antimeridian geometry required."""
    result=[]
    for f in layer["features"]:
        name=str(f["properties"].get(name_field) or "").strip()
        if not name:raise GISInputError(f"Missing district label field {name_field}")
        for p in polygons(f["geometry"]):
            outer=p[0];xs=[c[0] for c in outer];ys=[c[1] for c in outer]
            if max(xs)-min(xs)>180:raise GISInputError("Antimeridian polygons not supported for district join")
            result.append((name,(min(xs),min(ys),max(xs),max(ys)),p))
    return result
def membership(lat,lon,index):
    inside=set();border=set()
    for name,(xmin,ymin,xmax,ymax),p in index:
        if xmin-1e-10<=lon<=xmax+1e-10 and ymin-1e-10<=lat<=ymax+1e-10:
            state=polygon_location(lon,lat,p)
            if state==1:inside.add(name)
            elif state==0:border.add(name)
    # report overlap/border conservatively, even if one neighboring district contains point
    names=sorted(inside|border)
    if not names:return "outside_imported_polygons",[]
    if border:return "boundary_or_ambiguous",names
    if len(inside)>1:return "overlapping_polygons",names
    return "inside",names
def classify(events,index):
    result=[]
    for e in events:
        status,names=membership(e["lat"],e["lon"],index)
        result.append(dict(e,district_status=status,district_matches="; ".join(names),district=names[0] if status=="inside" else None))
    return result

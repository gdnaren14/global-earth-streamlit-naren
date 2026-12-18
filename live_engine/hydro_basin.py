"""Bounded WGS84 HydroBASINS GeoJSON import and vector KML export.

No geometry is inferred from rain or runoff. Input must be provider polygons,
already reprojected and split at the antimeridian (use GIS first).
"""
import json,math
from pathlib import Path
from ._core.grid import sha256
from ._core.render import document,node,xml
from ._core.store import atomic_bytes

MAX_POINTS=300_000
def polygons(g):
    if g["type"]=="Polygon":return [g["coordinates"]]
    if g["type"]=="MultiPolygon":return g["coordinates"]
    raise ValueError("Expected Polygon/MultiPolygon")
def validate_geojson(obj):
    if obj.get("type")!="FeatureCollection" or not isinstance(obj.get("features"),list) or not 1<=len(obj["features"])<=10000:raise ValueError("Expected bounded FeatureCollection")
    if obj.get("crs"):raise ValueError("Use RFC7946 WGS84 GeoJSON with no legacy CRS")
    count=0;ids=set()
    for f in obj["features"]:
        if f.get("type")!="Feature" or not isinstance(f.get("properties"),dict):raise ValueError("Invalid feature")
        ident=str(f["properties"].get("HYBAS_ID",f.get("id","")))
        if not ident or len(ident)>64 or ident in ids:raise ValueError("Unique nonempty basin identifiers required")
        ids.add(ident)
        for poly in polygons(f["geometry"]):
            if not poly:raise ValueError("Empty polygon")
            for ring in poly:
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError("Closed ring required")
                for p in ring:
                    if len(p)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in p) or not -180<=p[0]<=180 or not -90<=p[1]<=90:raise ValueError("Invalid WGS84 coordinate")
                if any(abs(a[0]-b[0])>180 for a,b in zip(ring,ring[1:])):raise ValueError("Split polygon at the antimeridian")
                if abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:])))<1e-12:raise ValueError("Degenerate ring")
                count+=len(ring)
                if count>MAX_POINTS:raise ValueError("Simplify vector to 300,000 points")
    return obj
def read(path,kind,product,source_url,processing):
    p=Path(path)
    if p.stat().st_size>30*1024*1024:raise ValueError("GeoJSON over 30 MiB")
    o=validate_geojson(json.loads(p.read_text()))
    if kind not in ("model","synthetic"):raise ValueError("Invalid basin mode")
    if kind=="model" and (o.get("synthetic_fixture") or "fixtures" in p.resolve().parts):raise ValueError("Synthetic polygons are not provider basin boundaries")
    if not product or not source_url.startswith("https://") or not processing:raise ValueError("Explicit basin provenance required")
    return {"kind":kind,"source":"HydroBASINS or authorized watershed source" if kind=="model" else "Illustrative synthetic basin geometry","provider_product_id":product,"source_url":source_url,"source_sha256":sha256(p),"processing":processing,"geojson":o}
def save(root,b):
    validate_geojson(b["geojson"]);atomic_bytes(Path(root)/"basins.json",json.dumps(b,allow_nan=False,separators=(",",":")).encode())
def load(root):
    b=json.loads((Path(root)/"basins.json").read_text());validate_geojson(b["geojson"])
    if b["kind"] not in ("model","synthetic"):raise ValueError("Invalid basin mode")
    return b
def kml(b):
    validate_geojson(b["geojson"]);r,d=document(("SYNTHETIC — NOT REAL BASINS" if b["kind"]=="synthetic" else "Imported watershed boundaries"))
    node(d,"description",b["source"]+" | "+b["provider_product_id"]+" | "+b["processing"]+" | "+b["source_url"])
    for f in b["geojson"]["features"]:
        p=node(d,"Placemark");node(p,"name",str(f["properties"].get("HYBAS_ID",f.get("id"))));mg=node(p,"MultiGeometry")
        for poly in polygons(f["geometry"]):
            g=node(mg,"Polygon")
            for i,ring in enumerate(poly):
                l=node(node(g,"outerBoundaryIs" if i==0 else "innerBoundaryIs"),"LinearRing")
                node(l,"coordinates"," ".join(f"{x},{y},0" for x,y in ring))
    return xml(r)
def figure(b):
    import plotly.graph_objects as go
    fig=go.Figure()
    for f in b["geojson"]["features"]:
        name=str(f["properties"].get("HYBAS_ID",f.get("id")))
        x=[];y=[]
        for poly in polygons(f["geometry"]):
            for ring in poly:x.extend([p[0] for p in ring]+[None]);y.extend([p[1] for p in ring]+[None])
        fig.add_trace(go.Scattergeo(lon=x,lat=y,mode="lines",name=name,line={"color":"#20a6a7","width":1.5},showlegend=False,hovertemplate=name+"<extra></extra>"))
    fig.update_geos(projection_type="equirectangular",showland=True,landcolor="#e4e9de",showocean=True,oceancolor="#e6f2fb")
    fig.update_layout(height=480,margin={"l":0,"r":0,"t":0,"b":0});return fig

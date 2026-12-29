"""Geometry utilities and polygon area summaries; input is WGS84, no hazard inference."""
import json,math
from shapely.geometry import shape,box,Point
from shapely.ops import unary_union
from shapely import make_valid
from .providers import DATA
from live_engine.coastal_v10b import engine as b
from live_engine.coastal_v10a import coastline, kml
EXTENTS={"India":(67,7,98,36),"Karnataka":(73,11,79,19),"Western Ghats":(72,8,78.6,21),"World":(-180,-80,180,85)}
def load_layer(name):
    if name not in ("reservoirs","rivers"):raise ValueError("Unknown layer")
    f=json.loads((DATA/(name+"_natural_earth_10m.geojson")).read_text())
    return [(x["properties"],shape(x["geometry"])) for x in f["features"]]
def select_geo(features,extent):
    region=box(*extent)
    return [(p,g) for p,g in features if not g.is_empty and g.intersects(region)]
def lines(features,extent):
    region=box(*extent);out=[]
    for p,g in features:
        if not g.intersects(region):continue
        g=g.intersection(region)
        for line in ([g] if g.geom_type=="LineString" else getattr(g,"geoms",[])):
            if line.geom_type=="LineString":out.extend(kml.split(list(line.coords)))
    return out
def basin_membership(features,lat,lon):
    p=Point(float(lon),float(lat))
    return [(a,g) for a,g in features if g.covers(p)]
def flood_polygon(raw):
    if len(raw)>20_000_000:raise ValueError("GeoJSON exceeds limit")
    f=b.geometries(raw)
    for _,g in f:
        if g.bounds[2]-g.bounds[0]>180:raise ValueError("Split antimeridian polygons before importing")
    return unary_union([g for _,g in f])
def area_km2(geom):
    # Spherical trapezoid approximation for lon/lat polygon segments; not survey-grade.
    R=6371.0088
    def ring(r):
        v=list(r.coords); total=0.
        for (x1,y1,*_),(x2,y2,*_) in zip(v,v[1:]):
            delta=math.radians(x2-x1)
            if abs(delta)>math.pi:raise ValueError("Antimeridian edge")
            total+=delta*(math.sin(math.radians(y1))+math.sin(math.radians(y2)))
        return abs(total)*R*R/2
    if geom.is_empty:return 0.
    if geom.geom_type=="Polygon":return max(0.,ring(geom.exterior)-sum(ring(x) for x in geom.interiors))
    return sum(area_km2(g) for g in getattr(geom,"geoms",[]))
def compare(a,b):
    return {"before_km2":area_km2(a),"after_km2":area_km2(b),"overlap_km2":area_km2(a.intersection(b)),
            "added_km2":area_km2(b.difference(a)),"removed_km2":area_km2(a.difference(b))}
def polygons_of(g):
    if g.is_empty:return []
    if g.geom_type in ("Polygon","MultiPolygon"):return [({},g)]
    return [x for h in getattr(g,"geoms",[]) for x in polygons_of(h)]

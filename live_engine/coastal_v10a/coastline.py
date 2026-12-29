"""Natural Earth 1:110m coastline; approximate geometry, not a survey."""
import json, math
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data"/"coastal_v10a"/"coastlines.geojson"
COAST_DATASETS={110:DATA,50:DATA.parent/"coastlines_50m.geojson"}
RIVER_DATA=DATA.parent/"rivers_50m.geojson"
LAND_DATA=DATA.parent/"land_50m.geojson"
R=6371.0088
def coords(lat,lon):
    lat,lon=float(lat),float(lon)
    if not(-90<=lat<=90 and -180<=lon<=180):raise ValueError("Invalid WGS84 coordinates")
    return lat,lon

@lru_cache(maxsize=3)
def load_lines(path):
    d=json.loads(path.read_text(encoding="utf-8"))
    if d["type"]!="FeatureCollection":raise ValueError("Invalid coastline dataset")
    out=[]
    for f in d["features"]:
        g=f["geometry"]
        for line in ([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []):
            out.append(tuple((coords(y,x)[1],coords(y,x)[0]) for x,y,*_ in line))
    if not out:raise ValueError("Empty coastline")
    return tuple(out)

def lines(scale=110):return load_lines(COAST_DATASETS[scale])
def rivers():return load_lines(RIVER_DATA)

def vector(lat,lon):
    y,x=map(math.radians,coords(lat,lon))
    return math.cos(y)*math.cos(x),math.cos(y)*math.sin(x),math.sin(y)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]
def norm(a):return math.sqrt(dot(a,a))
def angular(a,b):return math.atan2(norm(cross(a,b)),dot(a,b))
def haversine(lat,lon,lat2,lon2):return R*angular(vector(lat,lon),vector(lat2,lon2))
def segment_distance(p,a,b):
    """Minimum angular distance to the minor great-circle arc [a,b]."""
    n=cross(a,b);nlen=norm(n)
    if nlen<1e-12:return min(angular(p,a),angular(p,b))
    n=tuple(v/nlen for v in n)
    pp=tuple(v-dot(p,n)*w for v,w in zip(p,n));pl=norm(pp)
    best=min(angular(p,a),angular(p,b))
    if pl<1e-12:return best
    q=tuple(v/pl for v in pp)
    span=angular(a,b)
    for u in (q,tuple(-v for v in q)):
        if angular(a,u)+angular(u,b)<=span+1e-9:best=min(best,angular(p,u))
    return best
@lru_cache(maxsize=2)
def segments(scale=110):
    return tuple((vector(y,x),vector(y2,x2)) for line in lines(scale) for (x,y),(x2,y2) in zip(line,line[1:]))
@lru_cache(maxsize=2)
def segment_arrays(scale=110):
    import numpy as np
    ab=np.asarray(segments(scale),dtype=float);a,b=ab[:,0],ab[:,1]
    n=np.cross(a,b);length=np.linalg.norm(n,axis=1)
    good=length>1e-12
    n=n/np.where(good,length,1.)[:,None]
    span=np.arctan2(length,np.sum(a*b,axis=1))
    return a,b,n,span,good
@lru_cache(maxsize=4096)
def distance_km(lat,lon,scale=110):
    import numpy as np
    p=np.array(vector(lat,lon));a,b,n,span,good=segment_arrays(scale)
    def ang(x,y):
        return np.arctan2(np.linalg.norm(np.cross(x,y),axis=-1),np.sum(x*y,axis=-1))
    best=np.minimum(ang(a,p),ang(b,p))
    q=p-n*np.sum(n*p,axis=1)[:,None];length=np.linalg.norm(q,axis=1)
    valid=good & (length>1e-12)
    q=q/np.where(valid,length,1.)[:,None]
    for u in (q,-q):
        inside=valid & (ang(a,u)+ang(u,b)<=span+1e-9)
        best=np.minimum(best,np.where(inside,ang(p,u),np.inf))
    return float(R*np.min(best))

# Approximate city reference and offshore sampling points (not gauges or stations).
SITES={
 "Mangaluru, India":(12.91,74.85),"Karwar, India":(14.81,74.13),
 "Udupi, India":(13.34,74.75),"Kochi, India":(9.97,76.27),
 "Mumbai, India":(19.08,72.88),"Goa, India":(15.49,73.83),
 "Chennai, India":(13.08,80.27),"Visakhapatnam, India":(17.69,83.22),
 "Puri, India":(19.81,85.83),"Digha, India":(21.63,87.51),
 "Port Blair, India":(11.62,92.73),"Kavaratti, India":(10.57,72.64),
 "Colombo, Sri Lanka":(6.93,79.85),"Muscat, Oman":(23.59,58.41),
 "Chattogram, Bangladesh":(22.34,91.81),"Yangon, Myanmar":(16.84,96.17),
 "Jakarta, Indonesia":(-6.17,106.83),"Manila, Philippines":(14.59,120.98),
 "Tokyo, Japan":(35.68,139.77),"Sydney, Australia":(-33.87,151.21),
 "Cape Town, South Africa":(-33.93,18.42),"Lisbon, Portugal":(38.72,-9.14),
 "Rotterdam, Netherlands":(51.92,4.48),"Miami, USA":(25.76,-80.19),
 "Rio de Janeiro, Brazil":(-22.91,-43.17),"Lima, Peru":(-12.05,-77.04)
}
MARINE_SITES={
 "Arabian Sea off Mangaluru":(12.91,74.4),"Arabian Sea off Karwar":(14.8,73.7),
 "Arabian Sea off Mumbai":(19.0,72.1),"Bay of Bengal off Chennai":(13.1,80.8),
 "Bay of Bengal off Odisha":(19.3,86.1),"Indian Ocean south of Sri Lanka":(5.4,80.5),
 "Western Pacific":(20,130),"North Atlantic":(25,-70),"South Atlantic":(-25,-35),
 "Eastern Pacific":(15,-115),"Southern Indian Ocean":(-22,70)
}

from dataclasses import dataclass
from datetime import datetime
import math

@dataclass(frozen=True)
class Point:
    time: datetime
    lat: float
    lon: float
    pressure: float | None = None
    land: bool | None = None

def track(points):
    p = sorted(points, key=lambda x:x.time)
    for x in p:
        if x.time.utcoffset() is None or not (-90 <= x.lat <= 90 and -180 <= x.lon <= 180): raise ValueError('invalid point')
    if any(a.time == b.time for a,b in zip(p,p[1:])): raise ValueError('duplicate time')
    return p

def distance(a,b):
    x,y=map(math.radians,(a.lat,b.lat))
    d=math.radians(b.lon-a.lon)
    h=math.sin((y-x)/2)**2+math.cos(x)*math.cos(y)*math.sin(d/2)**2
    return 6371.0088*2*math.asin(math.sqrt(min(1,max(0,h))))

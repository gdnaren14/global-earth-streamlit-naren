"""Separate catalogue comparison; proximity is not event association."""
import math
from .model import R
from live_engine.seismic_v10g.evidence import stamp
def distance_km(lat,lon,lat2,lon2):
    if not all(math.isfinite(v) for v in (lat,lon,lat2,lon2)) or not (-90<=lat<=90 and -90<=lat2<=90 and -180<=lon<=180 and -180<=lon2<=180):raise ValueError("Invalid coordinates")
    a,b=map(math.radians,[lat,lat2])
    v=math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(math.radians(lon2-lon)/2)**2
    return 2*R*math.asin(math.sqrt(min(1,max(0,v))))
def compare(events,lat,lon,epoch,radius_km=300.,max_age_days=3650):
    if not 0<radius_km<=1000 or not 0<max_age_days<=7300 or not math.isfinite(epoch):raise ValueError("Invalid search bounds")
    out=[]
    for e in events:
        d=distance_km(lat,lon,float(e["lat"]),float(e["lon"]))
        dt=stamp(e["time_utc"])-epoch
        if d<=radius_km and abs(dt)<=max_age_days*86400:
            out.append(dict(id=e["id"],source=e["source"],time_utc=e["time_utc"],lat=e["lat"],lon=e["lon"],mag=e["mag"],mag_type=e["mag_type"],distance_km=d,time_difference_days=dt/86400,status=e["status"]))
    return sorted(out,key=lambda q:(q["distance_km"],abs(q["time_difference_days"])))

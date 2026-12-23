"""Catalogue summaries and local regional transect analysis; no hazard prediction."""
from .providers import parse_time
from .gis import xy,finite
from collections import Counter
from datetime import datetime
import csv,io,math
from live_engine.tectonic_v10a import engine as a
def monthly(events):
    counts=Counter(datetime.fromisoformat(parse_time(e["time"])).strftime("%Y-%m") for e in events)
    return [{"month":m,"reported_events":counts[m]} for m in sorted(counts)]
def transect(events,start,end,half_width_km):
    """Local equirectangular projection; restricted to short regional transects."""
    x0,y0=xy(start);x1,y1=xy(end)
    length=a.distance(y0,x0,y1,x1)
    if not 0<length<=700 or max(abs(y0),abs(y1))>60 or not 0<half_width_km<=150:raise ValueError("Use a regional transect 0–700 km long below 60° latitude, half-width ≤150 km")
    scale=111.195*math.cos(math.radians((y0+y1)/2))
    dx=(x1-x0)*scale;dy=(y1-y0)*111.195
    L=math.hypot(dx,dy)
    if L>750:raise ValueError("Transect crosses antimeridian or is too long")
    rows=[]
    for e in events:
        x=(e["lon"]-x0)*scale;y=(e["lat"]-y0)*111.195
        along=(x*dx+y*dy)/L;cross=(-x*dy+y*dx)/L
        if 0<=along<=L and abs(cross)<=half_width_km:rows.append(dict(e,along_km=round(along,3),cross_km=round(cross,3)))
    return L,sorted(rows,key=lambda e:e["along_km"])
def elevation_profile(raw,length):
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not {"distance_km","elevation_m"}.issubset(reader.fieldnames or []):raise ValueError("Required distance_km and elevation_m")
    rows=[];last=-1
    for r in reader:
        d=float(r["distance_km"]);z=float(r["elevation_m"])
        if not all(map(finite,(d,z))) or not 0<=d<=length or d<=last:raise ValueError("Profile distances must be finite, increasing and within transect")
        rows.append(dict(distance_km=d,elevation_m=z));last=d
    if len(rows)<2:raise ValueError("Two or more profile samples required")
    return rows

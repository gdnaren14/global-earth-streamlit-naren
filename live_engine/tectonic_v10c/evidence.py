"""Descriptive catalogue association only; do not infer induced seismicity or causality."""
from datetime import datetime,timedelta
from collections import Counter
import math
from live_engine.tectonic_v10a import engine as a
from live_engine.tectonic_v10b.providers import parse_time
from .deformation import records,number,point
def historical(raw):
    out=[];seen=set()
    for r in records(raw,["event_id","time_utc","latitude","longitude","title","category","reference"],20000):
        id=r["event_id"].strip();lat,lon=point(r)
        if not id or id in seen or not r["reference"].strip() or not r["title"].strip():raise ValueError("Unique ID, title and reference required")
        seen.add(id)
        out.append(dict(id=id,time=parse_time(r["time_utc"]),lat=lat,lon=lon,title=r["title"][:200],category=r["category"][:80],reference=r["reference"][:500]))
    return sorted(out,key=lambda r:r["time"])
def fault_distance(events,layer):
    lines=[]
    for f in layer["features"]:
        g=f["geometry"];parts=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []
        for part in parts:lines.append(dict(name=str(f["properties"].get("name") or "Unnamed mapped line"),coordinates=part))
    segments=sum(len(l["coordinates"])-1 for l in lines)
    if not segments:raise ValueError("No valid line segments")
    if segments*max(1,len(events))>300000:raise ValueError("Reduce event window or simplify the fault layer before calculating")
    out=[]
    for e in events:
        km,b=a.nearest_boundary(e["lat"],e["lon"],lines)
        out.append(dict(e,nearest_mapped_line=b["name"],distance_km=round(km,3)))
    return sorted(out,key=lambda r:r["distance_km"])
def water_levels(raw):
    out=[];seen=set()
    for r in records(raw,["site_id","time_utc","water_level_m","reference"],20000):
        id=r["site_id"].strip();t=parse_time(r["time_utc"])
        if not id or (id,t) in seen or not r["reference"].strip():raise ValueError("Unique site/epoch and reference required")
        seen.add((id,t));out.append(dict(site_id=id,time=t,water_level_m=number(r["water_level_m"]),reference=r["reference"][:500]))
    return sorted(out,key=lambda r:r["time"])
def observation_records(raw):
    rows=[];seen=set()
    for r in records(raw,["record_id","time_utc","latitude","longitude","record_type","reference"],20000):
        id=r["record_id"].strip();lat,lon=point(r)
        if not id or id in seen or not r["reference"].strip():raise ValueError("Unique reference record ID and source needed")
        seen.add(id);rows.append(dict(id=id,time=parse_time(r["time_utc"]),lat=lat,lon=lon,record_type=r["record_type"][:100],reference=r["reference"][:500]))
    return sorted(rows,key=lambda r:r["time"])
def equal_windows(events,lat,lon,center,days,radius_km,coverage_start,coverage_end):
    t=datetime.fromisoformat(parse_time(center));a0=datetime.fromisoformat(parse_time(coverage_start));b0=datetime.fromisoformat(parse_time(coverage_end))
    if not 1<=days<=90 or not 1<=radius_km<=500:raise ValueError("Invalid window or radius")
    delta=timedelta(days=days)
    if a0>t-delta or b0<t+delta:raise ValueError("Declared catalogue coverage must span both complete windows")
    near=a.nearby(events,lat,lon,radius_km)
    before=[];after=[]
    for r in near:
        dt=datetime.fromisoformat(parse_time(r["time"]))
        if t-delta<=dt<t:before.append(r)
        elif t<=dt<t+delta:after.append(r)
    return dict(before_count=len(before),after_count=len(after),window_days=days,radius_km=radius_km,before=before,after=after)

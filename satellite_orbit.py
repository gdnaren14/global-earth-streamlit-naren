"""Historical/user-provided TLE SGP4 tracks using Skyfield with built-in time tables."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
from skyfield.api import EarthSatellite,load,wgs84
from .satellite_gibs import parse_time
from .satellite_kml import NS,node
import xml.etree.ElementTree as E
SAMPLE_NAME="ISS (ZARYA) — historical example"
SAMPLE_LINE1="1 25544U 98067A   14020.93268519  .00009878  00000-0  18200-3 0  5082"
SAMPLE_LINE2="2 25544  51.6498 109.4756 0003572  55.9686 274.8005 15.49815350868473"
SAMPLE_TIME="2014-01-20T22:23:04Z"
SAMPLE_SOURCE="https://rhodesmill.org/skyfield/earth-satellites.html"
def checksum(line):
    if len(line)!=69 or not line[-1].isdigit():return False
    return sum(int(c) if c.isdigit() else 1 if c=="-" else 0 for c in line[:68])%10==int(line[-1])
def satellite(line1,line2,name="User-supplied satellite"):
    if not (line1.startswith("1 ") and line2.startswith("2 ") and checksum(line1) and checksum(line2) and line1[2:7]==line2[2:7]):
        raise ValueError("Invalid TLE line length, checksum, prefix, or catalogue match")
    ts=load.timescale(builtin=True)
    obj=EarthSatellite(line1,line2,name,ts)
    if not (0<=obj.model.ecco<1 and obj.model.no_kozai>0 and 0<=obj.model.inclo<=np.pi):
        raise ValueError("Invalid TLE orbital elements")
    return obj,ts
def track(line1,line2,start,minutes=100,step_seconds=60,name="User-supplied satellite"):
    if type(minutes)!=int or not 1<=minutes<=360 or type(step_seconds)!=int or not 15<=step_seconds<=300:
        raise ValueError("Track limit: 1–360 minutes, 15–300 second sampling")
    obj,ts=satellite(line1,line2,name)
    start_dt=parse_time(start)
    if len(start)==10:raise ValueError("Specify full UTC timestamp")
    epoch=obj.epoch.utc_datetime()
    offsets=list(range(0,minutes*60+1,step_seconds))
    if offsets[-1]!=minutes*60:offsets.append(minutes*60)
    times=[start_dt+timedelta(seconds=s) for s in offsets]
    if any(abs((t-epoch).total_seconds())>7*86400 for t in (times[0],times[-1])):
        raise ValueError("Track outside conservative ±7-day TLE epoch window; obtain newer/historical elements")
    t=ts.from_datetimes(times)
    state=obj.at(t)
    if any(m is not None for m in state.message):raise ValueError("SGP4 returned an error")
    gp=wgs84.geographic_position_of(state)
    lat,lon,alt=gp.latitude.degrees,gp.longitude.degrees,gp.elevation.km
    if not np.all(np.isfinite([lat,lon,alt])) or np.any(alt<0):
        raise ValueError("Invalid propagated coordinates")
    points=[{"utc":d.strftime("%Y-%m-%dT%H:%M:%SZ"),"lat":float(a),"lon":float(b),"alt_km":float(c)} for d,a,b,c in zip(times,lat,lon,alt)]
    return {"name":name,"epoch":epoch.isoformat(),"source":"user-supplied TLE" if line1!=SAMPLE_LINE1 or line2!=SAMPLE_LINE2 else SAMPLE_SOURCE,
            "catalog_number":obj.model.satnum,"points":points,"method":"SGP4/Skyfield WGS84; prediction, not measured position"}
def segments(points):
    groups=[]
    for p in points:
        if not groups or (groups[-1] and abs(p["lon"]-groups[-1][-1]["lon"])>180):groups.append([])
        groups[-1].append(p)
    return groups
def track_kml(result):
    root=E.Element("{"+NS+"}kml");doc=node(root,"Document")
    node(doc,"name",result["name"]+" — predicted ground track")
    node(doc,"description",f"{result['method']}; epoch {result['epoch']}; source {result['source']}; first {result['points'][0]['utc']}")
    for group in segments(result["points"]):
        if len(group)<2:continue
        mark=node(doc,"Placemark");node(mark,"name","Predicted ground track: "+group[0]["utc"])
        geometry=node(mark,"LineString");node(geometry,"tessellate",1);node(geometry,"altitudeMode","clampToGround")
        node(geometry,"coordinates"," ".join(f"{p['lon']:.7f},{p['lat']:.7f},0" for p in group))
    for p in result["points"][::max(1,len(result["points"])//12)]:
        mark=node(doc,"Placemark");node(mark,"name",p["utc"]);node(mark,"description",f"Predicted altitude {p['alt_km']:.2f} km above WGS84")
        t=node(mark,"TimeStamp");node(t,"when",p["utc"])
        point=node(mark,"Point");node(point,"coordinates",f"{p['lon']:.7f},{p['lat']:.7f},0")
    return E.tostring(root,encoding="utf-8",xml_declaration=True)

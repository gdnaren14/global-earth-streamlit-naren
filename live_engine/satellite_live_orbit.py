"""SGP4 predicted Earth-fixed tracks; WGS84 subpoints. Not operational telemetry."""
from datetime import datetime, timedelta, timezone
import math
import numpy as np
from skyfield.api import EarthSatellite, load, wgs84
from skyfield.framelib import itrs
from .satellite_live_catalog import utc
SAMPLE_NAME="ISS (ZARYA) — historical example"
SAMPLE_LINE1="1 25544U 98067A   14020.93268519  .00009878  00000-0  18200-3 0  5082"
SAMPLE_LINE2="2 25544  51.6498 109.4756 0003572  55.9686 274.8005 15.49815350868473"
SAMPLE_TIME="2014-01-20T22:23:04Z"
SAMPLE_SOURCE="https://rhodesmill.org/skyfield/earth-satellites.html"
MAX_AGE_DAYS=7

def checksum(line):
    return len(line)==69 and line[-1].isdigit() and sum(int(c) if c in "0123456789" else c=="-" for c in line[:68])%10==int(line[-1])

def from_tle(line1,line2,name):
    if not (line1.startswith("1 ") and line2.startswith("2 ") and checksum(line1) and checksum(line2) and line1[2:7]==line2[2:7]):
        raise ValueError("TLE prefix, checksum, catalogue number or line length invalid")
    ts=load.timescale(builtin=True)
    return EarthSatellite(line1,line2,name,ts),ts

def from_omm(row):
    ts=load.timescale(builtin=True)
    explicit={**row}
    # sgp4 expects the UTC epoch without timezone suffix.
    explicit["EPOCH"]=utc(row["EPOCH"]).replace(tzinfo=None).isoformat(timespec="microseconds")
    return EarthSatellite.from_omm(ts,explicit),ts

def propagate(obj,ts,start,minutes=100,step=60,source="",kind="provider_model"):
    if type(minutes)!=int or not 1<=minutes<=1440 or type(step)!=int or not 60<=step<=600:
        raise ValueError("Track limits: 1–1440 minutes; 60–600 second step")
    if not (0<=obj.model.ecco<1 and 0<obj.model.no_kozai and 0<=obj.model.inclo<=math.pi):
        raise ValueError("Invalid orbital elements")
    start_dt=utc(start);epoch=obj.epoch.utc_datetime()
    offsets=list(range(0,minutes*60+1,step))
    if offsets[-1]!=minutes*60:offsets.append(minutes*60)
    times=[start_dt+timedelta(seconds=s) for s in offsets]
    if max(abs((x-epoch).total_seconds()) for x in (times[0],times[-1]))>MAX_AGE_DAYS*86400:
        raise ValueError("Requested track exceeds ±7-day epoch limit; choose a valid time or refresh elements")
    st=obj.at(ts.from_datetimes(times))
    if any(x is not None for x in st.message):raise ValueError("SGP4 reported an error")
    p=wgs84.geographic_position_of(st);lat=p.latitude.degrees;lon=p.longitude.degrees;alt=p.elevation.km
    xyz=st.frame_xyz(itrs).km.T
    if not np.all(np.isfinite([lat,lon,alt])) or not np.all(np.isfinite(xyz)) or np.any(alt<0):
        raise ValueError("Invalid propagated coordinates")
    points=[dict(utc=t.isoformat().replace("+00:00","Z"),lat=float(a),lon=float(b),alt_km=float(c),xyz=[float(v) for v in x]) for t,a,b,c,x in zip(times,lat,lon,alt,xyz)]
    return {"schema":1,"name":obj.name,"catalog_number":int(obj.model.satnum),"epoch":epoch.isoformat().replace("+00:00","Z"),
            "source":source,"kind":kind,"method":"SGP4 / Skyfield; WGS84 geodetic subpoint; Earth-fixed ITRS xyz km. Predicted, not telemetry.",
            "points":points,"period_min":float(2*math.pi/obj.model.no_kozai)}

def segments(points):
    result=[]
    for p in points:
        if not result or abs(p["lon"]-result[-1][-1]["lon"])>180:result.append([])
        result[-1].append(p)
    return result

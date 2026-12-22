"""Bounded intake, provenance, and descriptive space/time comparisons."""
import csv
import io
import math
import hashlib
from pathlib import Path
from live_engine.seismic_v10j.evidence import (
    bundled_reports, read_uploaded_reports, utc, iso, distance_km, string
)
from live_engine.seismic_v10k.catalogue import archive
ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/"data/seismic_mining/fixtures"
HEADER=["record_id","site_label","latitude","longitude","start_utc","end_utc","record_reference"]
MAX_BYTES=1_000_000
MAX_RECORDS=1000
def sha(raw):return hashlib.sha256(raw).hexdigest()
def bulletin(raw=None):
    """SM001: Uploaded claims remain operator-transcribed, not authenticated."""
    rows=bundled_reports() if raw is None else read_uploaded_reports(raw)
    return [{**r,"verification":"Not independently authenticated"} for r in rows]
def mining_records(raw):
    """SM002: User-authorized interval records only; no scraping or inferred sites."""
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("CSV size invalid")
    try:
        reader=csv.reader(io.StringIO(raw.decode("utf-8-sig")),strict=True)
        if next(reader)!=HEADER:raise ValueError("Exact header required: "+",".join(HEADER))
        result=[];seen=set()
        for i,row in enumerate(reader):
            if i>=MAX_RECORDS or len(row)!=len(HEADER):raise ValueError("Row shape or record cap exceeded")
            rid,site,lat,lon,a,b,ref=row
            rid=string(rid,"record ID",80);site=string(site,"site label",120);ref=string(ref,"record reference",200)
            if rid in seen:raise ValueError("Duplicate record ID")
            seen.add(rid);lat=float(lat);lon=float(lon)
            if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError("Invalid coordinate")
            a=utc(a);b=utc(b)
            if b<a:raise ValueError("End precedes start")
            result.append(dict(record_id=rid,site_label=site,latitude=lat,longitude=lon,start_utc=iso(a),end_utc=iso(b),record_reference=ref,provenance="Authorized upload; operator claim, not authenticated"))
        if not result:raise ValueError("No activity records")
        return result
    except (csv.Error,UnicodeError,StopIteration,OverflowError,TypeError) as exc:raise ValueError("Invalid CSV") from exc
def site_points(rows):
    """SM003: Geographic points from uploaded records; not a quarry inventory."""
    return [{k:r[k] for k in ("record_id","site_label","latitude","longitude","provenance")} for r in rows]
def historical():
    """SM012: Existing source archive; no mining event database."""
    return archive()
def correlations(event,rows):
    """SM013: Geometry + time intervals, no causal inference or ranking."""
    t=utc(event["origin_utc"])
    result=[]
    for r in rows:
        a,b=utc(r["start_utc"]),utc(r["end_utc"])
        offset=(a-t).total_seconds() if t<a else (t-b).total_seconds() if t>b else 0.0
        result.append(dict(record_id=r["record_id"],distance_km=distance_km(event,r),time_interval_contains_origin=a<=t<=b,seconds_to_interval=offset,note="Descriptive association only; location and time uncertainties not modeled"))
    return result
def depth_interval(depth,error=None):
    """SM010: Explicit user-supplied symmetric uncertainty; no fitted depth."""
    def n(v):
        if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not 0<=v<=800:raise ValueError("Depth and uncertainty must be 0–800 km")
        return float(v)
    d=n(depth)
    if error is None:return dict(reported_depth_km=d,lower_km=None,upper_km=None,interpretation="Uncertainty not supplied")
    e=n(error)
    return dict(reported_depth_km=d,lower_km=d-e,upper_km=d+e,interpretation="Arithmetic interval only; no confidence level assumed; negative bound not clipped")

"""Strict import, neutral catalogue comparison, and provenance. Standard library only."""
import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "data/seismic_v10j/fixtures"
IST = timezone(timedelta(hours=5, minutes=30))
MAX_REPORT_BYTES = 256_000
MAX_WAVE_BYTES = 3_000_000
MAX_ROWS = 20_000
MAX_TRACES = 12
KINDS = {"user_bulletin", "media_attribution", "operator_transcribed_authority", "operator_report", "synthetic"}
TYPES = {"earthquake", "non-earthquake", "not specified"}
FIELDS = {"report_id","source","source_kind","source_url","region","origin_utc","latitude","longitude","magnitude","magnitude_type","depth_km","review_status","reported_type","notes"}
WAVE_HEADER = ["station_id","channel","timestamp_utc","value","unit"]
UNITS = {"counts", "m/s", "m/s^2", "m", "mm/s", "mm/s^2"}
CHECKLIST = [
    "Original authority bulletin and event identifier obtained",
    "Physical source type explicitly stated by authority",
    "Original waveform files and station metadata obtained",
    "Instrument response and timing quality reviewed by specialist",
    "Independent catalogue or specialist review obtained",
    "Any reported industrial activity checked by competent local authority",
]
AUTHORITY_LINKS = [
    ("National Centre for Seismology (NCS)", "https://riseq.seismo.gov.in/"),
    ("KSNDMC — Karnataka state monitoring", "https://ksndmc.org/en/Activities/Geological"),
    ("USGS earthquake catalogue", "https://earthquake.usgs.gov/earthquakes/search/"),
    ("EarthScope", "https://www.earthscope.org/"),
    ("GFZ GEOFON", "https://geofon.gfz.de/"),
]

def utc(value):
    if not isinstance(value,str) or len(value)>40 or "T" not in value:
        raise ValueError("Require an ISO 8601 date and time with timezone")
    try:
        d=datetime.fromisoformat(value.replace("Z","+00:00"))
        if d.tzinfo is None or d.utcoffset() is None:
            raise ValueError("Timezone required")
        return d.astimezone(timezone.utc)
    except (ValueError, OverflowError, TypeError) as exc:
        raise ValueError("Invalid timezone-aware ISO timestamp") from exc

def iso(d):
    return d.astimezone(timezone.utc).isoformat().replace("+00:00","Z")

def bounded_number(x, low, high, name):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not low<=x<=high or not math.isfinite(x):
        raise ValueError(f"Invalid {name}")
    return float(x)

def string(x, name, limit=500, empty=False):
    if not isinstance(x,str) or len(x)>limit or (not empty and not x.strip()) or any(ord(c)<32 for c in x):
        raise ValueError(f"Invalid {name}")
    return x.strip()

def validate_report(row):
    if not isinstance(row,dict) or row.keys()!=FIELDS:
        raise ValueError("Report fields must match supplied JSON template exactly")
    r={k:string(row[k],k,1500 if k in ("notes","source_url") else 250,k in ("notes","source_url")) for k in FIELDS-{"latitude","longitude","magnitude","depth_km"}}
    if r["source_kind"] not in KINDS or r["reported_type"] not in TYPES:
        raise ValueError("Invalid provenance or reported type")
    if r["source_url"]:
        url=urlsplit(r["source_url"])
        if url.scheme!="https" or not url.hostname or url.username or url.password:
            raise ValueError("Source URL must be HTTPS and contain no credentials")
    for key,lo,hi in [("latitude",-90,90),("longitude",-180,180),("magnitude",-5,10),("depth_km",0,800)]:
        r[key]=bounded_number(row[key],lo,hi,key)
    r["origin_utc"]=iso(utc(r["origin_utc"]))
    return r

def strict_object(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError("Duplicate JSON key")
        result[key]=value
    return result

def reports_from_bytes(raw):
    if not isinstance(raw,bytes) or not raw or len(raw)>MAX_REPORT_BYTES:
        raise ValueError("Report JSON must be 1–256000 bytes")
    try:
        rows=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=strict_object)
    except (ValueError,UnicodeError,RecursionError) as exc:
        raise ValueError("Invalid report JSON") from exc
    if not isinstance(rows,list) or not 1<=len(rows)<=20:
        raise ValueError("Expected 1–20 reports")
    records=[validate_report(row) for row in rows]
    if len({r["report_id"] for r in records})!=len(records):
        raise ValueError("Duplicate report ID")
    return records

def bundled_reports():
    return reports_from_bytes((FIXTURES/"reports.json").read_bytes())

def read_uploaded_reports(raw):
    """An uploaded claim is never promoted to a verified primary source."""
    rows=reports_from_bytes(raw)
    for r in rows:
        if r["source_kind"]=="synthetic": continue
        r["source_kind"]="operator_report" if r["source_kind"] not in {"operator_transcribed_authority","media_attribution"} else r["source_kind"]
    return rows

def summary(rows):
    """Report claims, not the physical source. Reviewed is not a source type."""
    reported={r["reported_type"] for r in rows if r["source_kind"]!="synthetic"}-{"not specified"}
    if len(reported)>1:
        label="Conflicting reported classifications; specialist review required"
    elif reported=={"earthquake"}:
        label="Earthquake reported; physical origin not independently established"
    elif reported=={"non-earthquake"}:
        label="Non-earthquake reported; physical origin not independently established"
    else:
        label="Physical source not specified in supplied reports"
    return {"reported_summary":label,"independently_verified":False,"verified_classification":"Unestablished"}

def distance_km(a,b):
    lat1,lat2=map(math.radians,[a["latitude"],b["latitude"]])
    dlat=lat2-lat1; dlon=math.radians(b["longitude"]-a["longitude"])
    h=math.sin(dlat/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 6371.0088*2*math.asin(math.sqrt(min(1,max(0,h))))

def compare(a,b):
    return {"report_a":a["report_id"],"report_b":b["report_id"],
            "absolute_origin_delta_s":abs((utc(a["origin_utc"])-utc(b["origin_utc"])).total_seconds()),
            "epicentre_separation_km":distance_km(a,b),
            "absolute_reported_magnitude_delta":round(abs(a["magnitude"]-b["magnitude"]),6),
            "absolute_reported_depth_delta_km":abs(a["depth_km"]-b["depth_km"]),
            "magnitude_type_comparable":a["magnitude_type"]==b["magnitude_type"] and a["magnitude_type"].lower()!="unspecified",
            "association":"Not independently established"}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def waveform_from_bytes(raw):
    """CSV only; no automatic event association, calibration, or source judgement."""
    if not isinstance(raw,bytes) or not raw or len(raw)>MAX_WAVE_BYTES:
        raise ValueError("Waveform CSV must be 1–3000000 bytes")
    try:
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
        if reader.fieldnames!=WAVE_HEADER: raise ValueError("Invalid header; use exact example")
        traces=defaultdict(list); units={}; seen=set()
        for count,row in enumerate(reader,1):
            if count>MAX_ROWS: raise ValueError("Too many samples")
            if None in row or any(v is None for v in row.values()): raise ValueError("Malformed CSV row")
            sid=string(row["station_id"],"station",64); channel=string(row["channel"],"channel",32)
            key=(sid,channel); unit=row["unit"]
            if unit not in UNITS or (key in units and units[key]!=unit): raise ValueError("Invalid or inconsistent trace unit")
            t=utc(row["timestamp_utc"])
            v=float(row["value"])
            if not math.isfinite(v): raise ValueError("Nonfinite sample")
            if (key,t) in seen: raise ValueError("Duplicate trace timestamp")
            seen.add((key,t)); units[key]=unit; traces[key].append((t,v))
            if len(traces)>MAX_TRACES: raise ValueError("Too many traces")
        if not traces: raise ValueError("No waveform samples")
    except (csv.Error,UnicodeError,OverflowError) as exc:
        raise ValueError("Invalid waveform CSV") from exc
    return [{"station_id":k[0],"channel":k[1],"unit":units[k],"samples":sorted(v)} for k,v in sorted(traces.items())]

def coverage(trace):
    from statistics import median
    samples=trace["samples"]
    ds=[(b[0]-a[0]).total_seconds() for a,b in zip(samples,samples[1:])]
    step=median(ds) if ds else None
    # Descriptive cadence outliers only, not an authoritative gap determination.
    return {"station_id":trace["station_id"],"channel":trace["channel"],"unit":trace["unit"],
            "samples":len(samples),"start_utc":iso(samples[0][0]),"end_utc":iso(samples[-1][0]),
            "median_interval_s":step,"intervals_over_1_5x_median":sum(d>1.5*step for d in ds) if step else None}

def report_rows(rows):
    return [{**r,"origin_ist":utc(r["origin_utc"]).astimezone(IST).isoformat(),"verification":"Not independently verified"} for r in rows]

"""Strict bounded wire schema. Data provenance is declared by sender, not independently certified."""
import re,math,json,hashlib
import numpy as np
from datetime import datetime,timezone
from live_engine.seismic_v10e.stream import codes
MAX_BODY=6_000_000
MAX_SAMPLES=120_000
SOURCE_UNITS={"historical_replay":"counts","seedlink_capture":"counts","synthetic_acceleration":"m/s²","user_calibrated_acceleration":"m/s²"}
DEMO_KINDS={"historical_replay","synthetic_acceleration"}
def epoch_now():return datetime.now(timezone.utc).timestamp()
def iso(t):return datetime.fromtimestamp(t,timezone.utc).isoformat().replace("+00:00","Z")
def numeric(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)):raise ValueError("Numeric field expected")
    try:x=float(x)
    except (OverflowError,ValueError) as e:raise ValueError("Invalid numeric field") from e
    if not math.isfinite(x):raise ValueError("Nonfinite number")
    return x
def sid(x):
    if not isinstance(x,str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,39}",x):raise ValueError("Station ID must be 1–40 uppercase ASCII letters, digits, _ or -")
    return x
def stream_id(x):
    if not isinstance(x,str) or ".".join(codes(x))!=x:raise ValueError("Canonical exact NSLC required")
    return x
def text(x,n=120):
    if not isinstance(x,str) or not 1<=len(x)<=n or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in x):raise ValueError("Invalid text")
    return x
def station(v):
    if not isinstance(v,dict) or set(v)!={"station_id","label","lat","lon","stream_id","source_kind","location_basis","publish_kml"}:raise ValueError("Unexpected/missing station fields")
    source=v["source_kind"]
    if not isinstance(source,str) or source not in SOURCE_UNITS:raise ValueError("Unknown source kind")
    lat,lon=numeric(v["lat"]),numeric(v["lon"])
    if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError("Invalid coordinates")
    basis=v["location_basis"]
    if basis not in ("provider_metadata","illustrative_town_center","operator_declared"):raise ValueError("Unknown location basis")
    if source=="synthetic_acceleration" and basis!="illustrative_town_center":raise ValueError("Synthetic station must use clearly illustrative locations")
    if type(v["publish_kml"]) is not bool:raise ValueError("publish_kml boolean required")
    return dict(station_id=sid(v["station_id"]),label=text(v["label"]),lat=lat,lon=lon,stream_id=stream_id(v["stream_id"]),source_kind=source,location_basis=basis,publish_kml=v["publish_kml"])
def packet(v,reg,now=None):
    if not isinstance(v,dict) or set(v)!={"stream_id","source_kind","units","rate_hz","t","x"}:raise ValueError("Unexpected/missing telemetry fields")
    if v["stream_id"]!=reg["stream_id"] or v["source_kind"]!=reg["source_kind"]:raise ValueError("Stream/source not authorized for registered station")
    if v["units"]!=SOURCE_UNITS[reg["source_kind"]]:raise ValueError("Unit mismatch")
    rate=numeric(v["rate_hz"])
    if not 0<rate<=1000:raise ValueError("Rate must be 0–1000 Hz")
    t,x=v["t"],v["x"]
    if not isinstance(t,list) or not isinstance(x,list) or not 2<=len(x)==len(t)<=MAX_SAMPLES:raise ValueError("Require 2–120000 paired samples")
    # Reject bool/string inputs before NumPy conversion.
    if any(type(q) not in (int,float) for q in t+x):raise ValueError("Expected numeric arrays")
    try:t=np.asarray(t,dtype=float);x=np.asarray(x,dtype=float)
    except (OverflowError,ValueError) as e:raise ValueError("Invalid measurement array") from e
    if not np.isfinite(t).all() or not np.isfinite(x).all() or np.max(np.abs(x))>1e12:raise ValueError("Invalid measurement array")
    if t[0]<0 or t[-1]> (epoch_now() if now is None else now)+300 or t[-1]-t[0]>86400:raise ValueError("Sample time window invalid (future tolerance 300 s, max span 24 h)")
    step=np.diff(t)*rate;k=np.rint(step)
    if np.any(step<=0) or np.any(k<1) or np.any(abs(step-k)>max(.002,np.spacing(max(abs(t[0]),abs(t[-1])))*rate*4)):raise ValueError("Non-monotonic or off-grid sample times")
    missing=int((k-1).sum())
    data=dict(stream_id=v["stream_id"],source_kind=v["source_kind"],units=v["units"],rate_hz=rate,t=t.tolist(),x=x.tolist())
    raw=json.dumps(data,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
    if len(raw)>MAX_BODY:raise ValueError("Packet too large")
    digest=hashlib.sha256(raw).hexdigest()
    summary=dict(packet_id=digest,stream_id=data["stream_id"],source_kind=data["source_kind"],units=data["units"],rate_hz=rate,sample_start=float(t[0]),sample_end=float(t[-1]),samples=len(t),missing_internal=missing,peak_abs=float(np.max(np.abs(x))),rms=float(np.sqrt(np.mean(x*x))))
    return data,raw,summary

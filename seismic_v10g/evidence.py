"""Imported operator evidence, with explicit provenance and no implied certification."""
import csv,io,math
from datetime import datetime,timezone
from live_engine.seismic_v10f.schema import sid,stream_id,text

def stamp(s):
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None:raise ValueError("Explicit timezone required")
    t=d.timestamp()
    if t<0 or t>4102444800:raise ValueError("Timestamp outside supported range")
    return t

def rows(raw, columns):
    if not 0<len(raw)<=500_000:raise ValueError("CSV must be 1–500000 bytes")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if reader.fieldnames!=columns:raise ValueError("CSV header mismatch: "+",".join(columns))
    out=list(reader)
    if len(out)>2000 or any(None in r or any(v is None for v in r.values()) for r in out):raise ValueError("Malformed or oversized CSV")
    return out

CLOCK_COLUMNS=["station_id","measured_utc","source","offset_ms","uncertainty_ms","lock_status","evidence_ref"]
CAL_COLUMNS=["station_id","stream_id","instrument_id","calibrated_utc","valid_until_utc","input_units","output_units","method","evidence_ref"]
def clock_rows(raw,now,synthetic=False,max_age_s=3600,limit_ms=5):
    out=[]
    for r in rows(raw,CLOCK_COLUMNS):
        sid(r["station_id"]);text(r["evidence_ref"],250);observed=stamp(r["measured_utc"])
        if r["source"] not in ("GPS","NTP","PTP","manual","unknown"):raise ValueError("Unsupported clock source")
        if r["lock_status"] not in ("locked","unlocked","unknown"):raise ValueError("Invalid declared lock status")
        offset=float(r["offset_ms"]);unc=float(r["uncertainty_ms"])
        if not math.isfinite(offset) or not math.isfinite(unc) or not 0<=unc<=1e9 or abs(offset)>1e9:raise ValueError("Invalid clock values")
        age=now-observed
        state=("future timestamp" if age<0 else "stale evidence" if age>max_age_s else
               "lock not established" if r["lock_status"]!="locked" else
               "review offset/uncertainty" if abs(offset)+unc>limit_ms else "within selected tolerance (declared)")
        out.append(dict(r,offset_ms=offset,uncertainty_ms=unc,age_s=age,status=state,
                        provenance="synthetic demonstration" if synthetic else "operator supplied; unverified"))
    return out

def calibration_rows(raw,now,synthetic=False):
    out=[]
    for r in rows(raw,CAL_COLUMNS):
        sid(r["station_id"]);stream_id(r["stream_id"]);text(r["instrument_id"]);text(r["method"]);text(r["evidence_ref"],250)
        start,end=stamp(r["calibrated_utc"]),stamp(r["valid_until_utc"])
        if end<=start:raise ValueError("Calibration validity interval invalid")
        if r["input_units"] not in ("counts","m/s²","m/s") or r["output_units"] not in ("m/s²","m/s","m"):raise ValueError("Unsupported calibration units")
        state="not yet valid" if now<start else "expired" if now>end else "within declared interval"
        out.append(dict(r,status=state,provenance="synthetic demonstration" if synthetic else "operator supplied; unverified"))
    return out

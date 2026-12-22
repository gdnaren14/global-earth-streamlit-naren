"""Bounded scientific diagnostics. Never infer actual clock lock, risk, or magnitude."""
import math, time
from collections import Counter
import numpy as np
from scipy.signal import welch
from live_engine.seismic_v10f.schema import packet, DEMO_KINDS

MAX_WINDOWS = 8
MAX_TOTAL_SAMPLES = 960_000

def continuity(windows):
    """Union sample ticks (not interpolated); conflicting repeated values retained as conflicts."""
    if not 1 <= len(windows) <= MAX_WINDOWS:
        raise ValueError("Select 1–8 archived windows")
    first = windows[0]
    signature = tuple(first[k] for k in ("stream_id","source_kind","units","rate_hz"))
    if sum(len(w["t"]) for w in windows) > MAX_TOTAL_SAMPLES:
        raise ValueError("Selected sample budget exceeded")
    # Validate each separately using the original gateway constraints, then a common grid.
    for w in windows:
        if tuple(w[k] for k in ("stream_id","source_kind","units","rate_hz")) != signature:
            raise ValueError("Mixed stream, source, unit or sampling rate")
        packet(w, {"stream_id": signature[0], "source_kind": signature[1]}, now=max(w["t"]))
    rate = float(signature[-1])
    origin = min(w["t"][0] for w in windows)
    if (max(w["t"][-1] for w in windows)-origin)*rate > 1e12:
        raise ValueError("Selected grid span too large")
    all_t = np.concatenate([np.asarray(w["t"],dtype=float) for w in windows])
    x = np.concatenate([np.asarray(w["x"],dtype=float) for w in windows])
    normalized=(all_t-origin)*rate
    ticks=np.rint(normalized).astype(np.int64)
    tol=max(.002,np.spacing(np.max(np.abs(all_t)))*rate*4)
    if np.any(abs(normalized-ticks)>tol):
        raise ValueError("Windows do not share an exact sample grid")
    order=np.argsort(ticks,kind="stable")
    ticks,x=ticks[order],x[order]
    unique, starts, counts=np.unique(ticks,return_index=True,return_counts=True)
    mins,maxs=np.minimum.reduceat(x,starts),np.maximum.reduceat(x,starts)
    conflicts=int(np.count_nonzero(mins!=maxs))
    delta=np.diff(unique)
    gi=np.flatnonzero(delta>1)
    missing=int(np.sum(delta[gi]-1))
    expected=int(unique[-1]-unique[0]+1)
    # Limit displayed gap list; exact total count stays available.
    gaps=[dict(start_utc_epoch=float(origin+(unique[i]+1)/rate),
               end_utc_epoch=float(origin+(unique[i+1]-1)/rate),
               missing_samples=int(delta[i]-1),
               missing_duration_s=float((delta[i]-1)/rate)) for i in gi[:1000]]
    return dict(stream_id=signature[0],source_kind=signature[1],units=signature[2],
                rate_hz=rate,windows=len(windows),raw_samples=len(ticks),
                unique_samples=len(unique),overlap_samples=int(len(ticks)-len(unique)),
                conflict_ticks=conflicts,expected_samples=expected,missing_samples=missing,
                gap_count=len(gi),coverage_pct=100*len(unique)/expected,
                first_sample=origin,last_sample=float(origin+unique[-1]/rate),gaps=gaps,
                gap_list_truncated=len(gi)>1000)

def receipt_order(history):
    """Order archive windows by receipt; IDs are hashes, not transport sequence counters."""
    rows=sorted(history,key=lambda s:(s["received"],s["packet_id"]))
    out=[];max_end=None
    counts=Counter(r["received"] for r in rows)
    for r in rows:
        # Same-second/equal timestamps have no known relative order.
        tied=counts[r["received"]]>1
        late=None if tied else bool(max_end is not None and r["sample_end"]<max_end)
        out.append(dict(packet_id=r["packet_id"],received=r["received"],
                        sample_start=r["sample_start"],sample_end=r["sample_end"],
                        archive_out_of_order=late,receipt_tie=tied,
                        sample_end_to_receipt_s=r["received"]-r["sample_end"]))
        max_end=r["sample_end"] if max_end is None else max(max_end,r["sample_end"])
    return out

def waveform_spectrum(w):
    """Welch PSD on longest contiguous run only; may contain signal, not certified noise."""
    packet(w,{"stream_id":w["stream_id"],"source_kind":w["source_kind"]},now=max(w["t"]))
    t=np.asarray(w["t"]);x=np.asarray(w["x"]);rate=float(w["rate_hz"])
    runs=np.split(x,np.flatnonzero(np.rint(np.diff(t)*rate)>1)+1)
    segment=max(runs,key=len)
    if len(segment)<32:raise ValueError("Need at least 32 contiguous samples")
    nperseg=min(256,len(segment))
    f,p=welch(segment,fs=rate,nperseg=nperseg,detrend="constant")
    return dict(frequency_hz=f.tolist(),psd=p.tolist(),units="("+w["units"]+")²/Hz",
                segment_samples=len(segment),excluded_samples=len(x)-len(segment),
                rms_about_mean=float(np.sqrt(np.mean((segment-segment.mean())**2))),
                median=float(np.median(segment)),mad=float(np.median(abs(segment-np.median(segment)))),
                frequency_resolution_hz=rate/nperseg)

def health(row, heartbeat_limit=120., sample_limit=300.):
    """Separate age indicators; historical/demo never advertised as live."""
    def check(age,limit):
        if age is None:return "unknown"
        if not math.isfinite(age) or age<0:return "clock inconsistency"
        return "recent" if age<=limit else "stale"
    beat=check(row["heartbeat_age_s"],heartbeat_limit)
    data=check(row["sample_age_s"],sample_limit)
    receipt=check(row["receipt_age_s"],sample_limit)
    if row["source_kind"] in DEMO_KINDS:overall="demonstration / historical"
    elif not row["enabled"]:overall="disabled"
    elif any(x!="recent" for x in (beat,data,receipt)):overall="review required"
    else:overall="recent receipts and samples (unverified)"
    return dict(station_id=row["station_id"],source_kind=row["source_kind"],
                heartbeat_status=beat,receipt_status=receipt,sample_status=data,
                heartbeat_age_s=row["heartbeat_age_s"],receipt_age_s=row["receipt_age_s"],
                sample_age_s=row["sample_age_s"],overall=overall)

def timed_read(client,n=3):
    """Bounded read-only API RTT from current dashboard host; not network-only delay."""
    if not 1<=n<=5:raise ValueError("1–5 requests")
    out=[]
    for i in range(n):
        start=time.perf_counter()
        try:
            client.stats()
        except Exception:
            out.append(dict(attempt=i+1,ok=False,rtt_ms=None))
        else:out.append(dict(attempt=i+1,ok=True,rtt_ms=(time.perf_counter()-start)*1000))
    return out

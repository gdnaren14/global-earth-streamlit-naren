"""Response removal research, strict metadata guard. No source attribution."""
import math
import warnings
import numpy as np
from live_engine.seismic_v10k.waveforms import metadata_match,trace_rows,channel_rows
def match(stream,inventory):
    """Existing exact ID, covering epoch, declared sample rate, response checks."""
    return metadata_match(stream,inventory)
def checked_channel(trace,inv):
    candidates=[]
    for net in inv:
        for sta in net:
            for c in sta:
                if ".".join((net.code,sta.code,c.location_code,c.code))!=trace.id:continue
                if c.start_date is not None and c.start_date>trace.stats.starttime:continue
                if c.end_date is not None and c.end_date<trace.stats.endtime:continue
                candidates.append(c)
    if len(candidates)!=1:raise ValueError("Exactly one channel epoch must cover full trace")
    c=candidates[0];r=c.response
    if c.sample_rate is None or not math.isclose(float(c.sample_rate),float(trace.stats.sampling_rate),rel_tol=1e-6):raise ValueError("Sample rate mismatch")
    if r is None or r.instrument_sensitivity is None or not r.response_stages:raise ValueError("Instrument response stages/sensitivity required")
    s=r.instrument_sensitivity
    if not math.isfinite(float(s.value)) or s.value<=0:raise ValueError("Invalid sensitivity")
    # Require motion units at input and recorded counts at output.
    if (s.input_units or "").strip().upper() not in {"M","M/S","M/S**2","M/S^2","M/S/S"} or (s.output_units or "").strip().upper() not in {"COUNTS","COUNT"}:raise ValueError("Unsupported sensitivity units")
    return c
def validate_filter(corners,fs,n):
    vals=tuple(float(x) for x in corners)
    if len(vals)!=4 or not all(map(math.isfinite,vals)) or not 0<vals[0]<vals[1]<vals[2]<vals[3]<fs/2:raise ValueError("Four increasing positive corners below Nyquist required")
    # A coarse frequency resolution check is a guard, not a filter suitability guarantee.
    if vals[1]<fs/n:raise ValueError("Second corner below one Fourier bin")
    return vals
def corrected_velocity(trace,inv,corners):
    """Band-limited nominal m/s estimate; calibrated measurement is not established."""
    n=int(trace.stats.npts);fs=float(trace.stats.sampling_rate)
    if n<128 or not math.isfinite(fs) or fs<=0 or np.ma.isMaskedArray(trace.data) or not np.isfinite(trace.data).all():raise ValueError("Require finite contiguous trace of >=128 samples")
    c=checked_channel(trace,inv);filt=validate_filter(corners,fs,n)
    t=trace.copy()
    # attach exact epoch after guard; call with inventory selected trace response
    t.stats.response=c.response
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            t.remove_response(output="VEL",pre_filt=filt,water_level=60,zero_mean=True,taper=True,taper_fraction=.05)
    except Exception as e:raise ValueError("Response removal failed; inspect metadata/filter") from e
    if not np.isfinite(t.data).all() or len(t.data)!=n:raise ValueError("Invalid corrected values")
    return t,{"trace_id":trace.id,"unit":"m/s (nominal response-corrected estimate)","pre_filt_hz":list(filt),"water_level_db":60,"taper_fraction":.05,
         "warnings":[str(w.message)[:300] for w in caught][:5],"note":"Caller must verify instrument metadata, counts, timing, noise and filter choice; not calibrated ground-motion evidence"}

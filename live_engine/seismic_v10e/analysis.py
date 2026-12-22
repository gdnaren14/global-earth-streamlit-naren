"""Research signal analytics. No earthquake classifier or magnitude inference from raw counts."""
import csv,io,math
import numpy as np
from scipy.signal import spectrogram
from obspy import read,read_inventory,UTCDateTime
from live_engine.seismic_v10d.sources import stationxml,MAX_BYTES
from live_engine.seismic_v10d.waveforms import quality,trace
from live_engine.seismic_v10a.core import number,magnitude_ml,timestamp
def contiguous(d):
    t=np.asarray(d["t"],float);x=np.asarray(d["x"],float)
    w=trace(d["sid"],t,x,d["rate"],"raw counts")
    if not quality(w)["timing_contiguous"]:raise ValueError("Timing gaps: select a contiguous trace; do not interpolate")
    return w
def time_frequency(d,nperseg=128):
    w=contiguous(d)
    if not isinstance(nperseg,int) or not 16<=nperseg<=len(w["x"]):raise ValueError("Window size must be 16 samples through trace length")
    f,t,p=spectrogram(w["x"],fs=w["rate"],window="hann",nperseg=nperseg,noverlap=nperseg//2,detrend="constant",scaling="density",mode="psd")
    return f,t,p
def calibrate(mseed,xml,output="VEL",prefilt=(.02,.05,10.,15.)):
    if not mseed or len(mseed)>MAX_BYTES or not xml or len(xml)>MAX_BYTES:raise ValueError("Missing or excessive file")
    stationxml(xml)  # safe XML parse first; reject DTD/ENTITY.
    st=read(io.BytesIO(mseed),format="MSEED");inv=read_inventory(io.BytesIO(xml),format="STATIONXML")
    if len(st)!=1 or not 64<=st[0].stats.npts<=120000:raise ValueError("One contiguous MiniSEED trace (64–120,000 samples) required")
    tr=st[0];a=tr.stats.starttime;b=tr.stats.endtime
    epochs=[]
    for net in inv:
        if net.code!=tr.stats.network:continue
        for sta in net:
            if sta.code!=tr.stats.station:continue
            for ch in sta:
                if ch.code==tr.stats.channel and ch.location_code==tr.stats.location and (ch.start_date is None or ch.start_date<=a) and (ch.end_date is None or ch.end_date>=b):
                    epochs.append(ch)
    if len(epochs)!=1 or epochs[0].response is None:raise ValueError("Exactly one response epoch must cover the complete matching NSLC trace")
    ch=epochs[0];sens=ch.response.instrument_sensitivity
    if sens is None or sens.value<=0 or sens.output_units.upper() not in ("COUNT","COUNTS") or not math.isclose(float(ch.sample_rate),tr.stats.sampling_rate,rel_tol=1e-6):
        raise ValueError("Missing counts response or mismatched sampling rate")
    if sens.input_units.upper() not in ("M","M/S","M/S**2","M/S^2","M/S/S"):raise ValueError("Expected metre-based motion sensor response")
    f=tuple(map(number,prefilt))
    if len(f)!=4 or not (0<f[0]<f[1]<f[2]<f[3]<tr.stats.sampling_rate/2):raise ValueError("Four ascending positive pre-filter corners below Nyquist")
    if output not in ("DISP","VEL","ACC"):raise ValueError("Unknown output")
    tr.data=np.asarray(tr.data,dtype=np.float64)
    if not np.isfinite(tr.data).all():raise ValueError("Non-finite input")
    tr.remove_response(inventory=inv,output=output,pre_filt=f,water_level=60,zero_mean=True,taper=True,taper_fraction=.05)
    if not np.isfinite(tr.data).all():raise ValueError("Nonfinite corrected output")
    return dict(sid=tr.id,t=np.arange(tr.stats.npts)/tr.stats.sampling_rate,x=tr.data,rate=tr.stats.sampling_rate,
                units={"DISP":"m","VEL":"m/s","ACC":"m/s²"}[output],prefilt=f,epoch_start=str(ch.start_date),epoch_end=str(ch.end_date),start_utc=str(a),water_level_db=60)
def character(d):
    w=contiguous(d);x=w["x"]-np.mean(w["x"])
    if len(x)<32:raise ValueError("At least 32 samples")
    rms=float(np.sqrt(np.mean(x*x)))
    if rms==0:return {"shape":"constant signal","rms_counts":0.0,"crest_factor":None,"excess_kurtosis":None}
    z=x/rms;crest=float(np.max(abs(z)));k=float(np.mean(z**4)-3)
    return {"shape":"impulsive-like waveform" if crest>=6 else "non-impulsive waveform","rms_counts":rms,"crest_factor":crest,"excess_kurtosis":k}
def local_magnitude(amplitude_mm,reference_mm,station_correction,confirmed):
    if not confirmed:raise ValueError("Confirm compatible Wood–Anderson amplitudes and externally validated regional reference/correction")
    return magnitude_ml(amplitude_mm,reference_mm,station_correction)
def paired_csv(raw):
    if len(raw)>2_000_000:raise ValueError("CSV too large")
    rd=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")));keys=("time_utc","gnss_e_mm","seismic_metric")
    if not set(keys)<=set(rd.fieldnames or []):raise ValueError("Required time_utc,gnss_e_mm,seismic_metric")
    rows=[]
    for i,row in enumerate(rd):
        if i>=10000:raise ValueError("At most 10,000 matched bins")
        rows.append((timestamp(row[keys[0]]).timestamp(),number(row[keys[1]]),number(row[keys[2]])))
    if len(rows)<8:raise ValueError("At least 8 synchronized observations")
    t,g,x=np.asarray(rows).T;dt=np.diff(t)
    if np.any(dt<=0) or not np.allclose(dt,dt[0],rtol=1e-6,atol=1e-6):raise ValueError("Paired UTC bins must be unique, ascending and regularly spaced")
    return t,g,x
def correlation(g,x,maxlag=5):
    g=np.asarray(g,float);x=np.asarray(x,float)
    if g.ndim!=1 or x.shape!=g.shape or not np.isfinite(g).all() or not np.isfinite(x).all() or not isinstance(maxlag,int) or not 0<=maxlag<=min(30,len(g)-8):raise ValueError("Invalid correlation inputs or lag")
    results=[]
    # Positive lag: compare GNSS at i+lag with seismic metric at i.
    for l in range(-maxlag,maxlag+1):
        a,b=(g[l:],x[:-l]) if l>0 else ((g[:l],x[-l:]) if l<0 else (g,x))
        v=None if np.ptp(a)==0 or np.ptp(b)==0 else float(np.corrcoef(a,b)[0,1])
        results.append(dict(lag_bins=l,paired_bins=len(a),pearson_r=v))
    return results

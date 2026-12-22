"""Raw-signal research. No source labels inferred, calibration or event matching."""
import numpy as np
from scipy.signal import spectrogram
from live_engine.seismic_v10j.evidence import waveform_from_bytes,iso,coverage
from live_engine.seismic_v10k.waveforms import parse_mseed
from live_engine.seismic_v10l.research import historic_waveform,descriptors
def validated(x,fs):
    a=np.asarray(x,dtype=float)
    if a.ndim!=1 or not 8<=len(a)<=250000 or not np.isfinite(a).all() or np.max(abs(a))>1e20:raise ValueError("Invalid signal; require 8–250000 bounded samples")
    if isinstance(fs,bool) or not np.isfinite(fs) or not .001<=fs<=10000:raise ValueError("Invalid sampling rate")
    return a,float(fs)
def from_trace(t,label):
    a,fs=validated(t.data,t.stats.sampling_rate)
    return dict(id=t.id,station=t.stats.network+"."+t.stats.station,fs=fs,values=a,unit="raw samples; calibration unconfirmed",start=str(t.stats.starttime),provenance=label)
def archived_trace():
    """SM004: Real archive example, source type/event not verified here."""
    return from_trace(historic_waveform(),"Historical ANMO archive, outside Karnataka; not source-labelled or event-associated")
def import_traces(raw,fmt):
    """SM005: Authorized recordings, labels never establish physical source."""
    if fmt=="MiniSEED 2":return [from_trace(t,"Operator-uploaded; no verified event association") for t in parse_mseed(raw)]
    if fmt!="CSV":raise ValueError("Unsupported format")
    result=[]
    for tr in waveform_from_bytes(raw):
        s=tr["samples"]
        if len(s)<8:raise ValueError("At least 8 samples per trace")
        dt=np.array([(b[0]-a[0]).total_seconds() for a,b in zip(s,s[1:])])
        interval=float(np.median(dt))
        if interval<=0 or not np.allclose(dt,interval,rtol=1e-3,atol=1e-6):raise ValueError("Irregular or missing samples; resample independently before import")
        a,fs=validated([x[1] for x in s],1/interval)
        result.append(dict(id=tr["station_id"]+"."+tr["channel"],station=tr["station_id"],fs=fs,values=a,unit="declared "+tr["unit"]+"; unverified",start=iso(s[0][0]),provenance="Operator-uploaded; no verified event association"))
    return result
def demo_trace():
    """A mathematical calibration example, not an earthquake or blast simulation."""
    fs=40.;t=np.arange(480)/fs
    return dict(id="SYNTHETIC.A",station="SYNTHETIC",fs=fs,values=np.sin(2*np.pi*2*t)+.3*np.sin(2*np.pi*5*t),unit="arbitrary units",start="synthetic index only",provenance="Synthetic two-tone mathematical signal; no physical source")
def phase_windows(x,fs,p,s):
    """SM006: RMS ratio in analyst-chosen nonoverlapping sample windows."""
    a,fs=validated(x,fs)
    if any(not isinstance(v,(int,np.integer)) or isinstance(v,bool) for v in (*p,*s)) or len(p)!=2 or len(s)!=2:raise ValueError("Require integer start/stop")
    i,j=p;k,l=s
    if not 0<=i<j<=k<l<=len(a) or j-i<2 or l-k<2:raise ValueError("Choose nonoverlapping ordered P/S windows, >=2 samples each")
    def rms(y):return float(np.sqrt(np.mean((y-y.mean())**2)))
    pr,sr=rms(a[i:j]),rms(a[k:l])
    return dict(p_centered_rms=pr,s_centered_rms=sr,p_over_s=pr/sr if sr>0 else None,p_seconds=[i/fs,j/fs],s_seconds=[k/fs,l/fs],note="Analyst windows only; no source threshold or automatic phase pick")
def spectrum(x,fs):
    """SM007: Single-sided Hann-window amplitude spectrum, mean removed."""
    a,fs=validated(x,fs);w=np.hanning(len(a));v=abs(np.fft.rfft((a-a.mean())*w))/w.sum()
    v[1:]*=2
    if len(a)%2==0:v[-1]*=.5
    return np.fft.rfftfreq(len(a),1/fs),v
def time_frequency(x,fs,nperseg=128):
    """SM008: Power spectral density using Hann windows, no source interpretation."""
    a,fs=validated(x,fs)
    if not isinstance(nperseg,int) or isinstance(nperseg,bool) or not 8<=nperseg<=4096:raise ValueError("Invalid segment length")
    n=min(nperseg,len(a));return spectrogram(a,fs,window="hann",nperseg=n,noverlap=n//2,detrend="constant",scaling="density",mode="psd")
def station_comparison(traces):
    """SM009: Per-trace coverage and descriptors. Distinct stations not event proof."""
    out=[]
    for t in traces:
        a,fs=validated(t["values"],t["fs"])
        out.append(dict(trace=t["id"],station=t["station"],start=t["start"],rate_hz=fs,duration_s=(len(a)-1)/fs,unit=t["unit"],**descriptors(a),provenance=t["provenance"]))
    return out

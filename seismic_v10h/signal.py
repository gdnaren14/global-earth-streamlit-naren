"""Gap-aware snapshot filtering, candidate triggers and spectral diagnostics."""
import math
import numpy as np
from scipy.signal import butter,sosfilt,sosfilt_zi,sosfiltfilt,spectrogram
from live_engine.seismic_v10f.schema import packet

def arrays(w):
    packet(w,{"stream_id":w["stream_id"],"source_kind":w["source_kind"]},now=max(w["t"]))
    t=np.asarray(w["t"],float);x=np.asarray(w["x"],float);fs=float(w["rate_hz"])
    runs=np.split(np.arange(len(t)),np.flatnonzero(np.rint(np.diff(t)*fs)>1)+1)
    return t,x,fs,runs

def bandpass(w,low,high,order=4,mode="causal"):
    t,x,fs,runs=arrays(w)
    if not 0<low<high<fs/2 or not isinstance(order,int) or not 1<=order<=6:raise ValueError("Require 0 < low < high < Nyquist, order 1–6")
    if mode not in ("causal","zero_phase"):raise ValueError("Unsupported filter mode")
    sos=butter(order,[low,high],btype="bandpass",fs=fs,output="sos")
    y=np.full(len(x),np.nan);skipped=0
    for i in runs:
        if len(i)<2:skipped+=len(i);continue
        if mode=="causal":y[i],_=sosfilt(sos,x[i],zi=sosfilt_zi(sos)*x[i[0]])
        else:
            try:y[i]=sosfiltfilt(sos,x[i])
            except ValueError:skipped+=len(i)
    return dict(t=t,y=y,fs=fs,runs=runs,mode=mode,skipped_samples=skipped,units=w["units"])

def sta_lta(w,sta_s=.25,lta_s=3.,on=4.,off=1.5):
    t,x,fs,runs=arrays(w)
    if not all(math.isfinite(z) for z in (sta_s,lta_s,on,off)) or not 0<sta_s<lta_s<=120 or not 1<=off<on<=100:
        raise ValueError("Invalid STA/LTA parameters")
    nsta=max(1,round(sta_s*fs));nlta=max(2,round(lta_s*fs))
    if nsta>=nlta:raise ValueError("STA must round to fewer samples than LTA")
    ratio=np.full(len(x),np.nan);triggers=[];total=0
    for ix in runs:
        if len(ix)<nlta:continue
        energy=x[ix]**2
        cs=np.r_[0.,np.cumsum(energy)]
        ends=np.arange(nlta,len(ix)+1)
        a=(cs[ends]-cs[ends-nsta])/nsta
        b=(cs[ends]-cs[ends-nlta])/nlta
        # A flat zero run yields ratio zero, not a spurious event.
        c=np.divide(np.maximum(a,0),b,out=np.zeros_like(a),where=b>np.finfo(float).tiny)
        ratio[ix[ends-1]]=c
        start=None
        def append(s,e,closed):
            nonlocal total
            total+=1
            if len(triggers)<1000:triggers.append(dict(start=float(t[s]),end=float(t[e]),closed=closed,peak_ratio=float(np.nanmax(ratio[s:e+1]))))
        for j,r in zip(ix[ends-1],c):
            if start is None and r>=on:start=int(j)
            elif start is not None and r<=off:append(start,int(j),True);start=None
        if start is not None:append(start,int(ix[-1]),False)
    return dict(t=t,ratio=ratio,triggers=triggers,total_triggers=total,sta_samples=nsta,lta_samples=nlta,
                valid_samples=int(np.isfinite(ratio).sum()))

def guided_pick(w,start,end,baseline_s=1.5,sigma=7.,smooth_s=.08):
    """Window-guided amplitude onset candidate; no automatic classification of P/S."""
    t,x,fs,runs=arrays(w)
    if not all(math.isfinite(v) for v in (start,end,baseline_s,sigma,smooth_s)) or not start<end or not .1<=baseline_s<=30 or not 2<=sigma<=50 or not .01<=smooth_s<=1:
        raise ValueError("Invalid search / baseline parameters")
    if start<t[0] or end>t[-1]:raise ValueError("Search window must lie within selected samples")
    search=np.flatnonzero((t>=start)&(t<=end))
    if len(search)<3:raise ValueError("Search window has fewer than 3 samples")
    n=max(1,round(smooth_s*fs))
    for ix in runs:
        # Require whole search and preceding baseline within a contiguous segment.
        if ix[0]<=search[0] and ix[-1]>=search[-1]:
            base=ix[(t[ix]>=start-baseline_s)&(t[ix]<start)]
            if len(base)<max(8,round(.8*baseline_s*fs)):raise ValueError("Insufficient contiguous pre-search baseline")
            center=float(np.median(x[base]))
            noise=1.4826*float(np.median(np.abs(x[base]-center)))
            if noise<=0:raise ValueError("Baseline noise scale is zero; choose another window")
            # Causal rolling RMS over the search only, no future samples.
            e=(x[search]-center)**2;cs=np.r_[0.,np.cumsum(e)]
            k=np.arange(1,len(e)+1);rms=np.sqrt(np.maximum(0,(cs[k]-cs[np.maximum(0,k-n)])/np.minimum(k,n)))
            hits=np.flatnonzero((rms>=sigma*noise)&(k>=n))
            pick=float(t[search[hits[0]]]) if len(hits) else None
            return dict(candidate_utc_epoch=pick,noise_mad_sigma=noise,threshold=sigma*noise,
                        search_start=start,search_end=end,method="guided trailing-RMS onset",sample_spacing_s=1/fs)
    raise ValueError("Search interval crosses a sample gap")

def longest(w):
    t,x,fs,runs=arrays(w);ix=max(runs,key=len)
    if len(ix)<32:raise ValueError("Need at least 32 contiguous samples")
    return t[ix],x[ix],fs,len(t)-len(ix)

def spectrum(w):
    t,x,fs,excluded=longest(w);n=len(x);window=np.hanning(n)
    amp=np.abs(np.fft.rfft((x-x.mean())*window))/window.sum()
    if n%2==0:amp[1:-1]*=2
    else:amp[1:]*=2
    f=np.fft.rfftfreq(n,1/fs);peak=int(np.argmax(amp[1:]))+1
    return dict(f=f,amplitude=amp,peak_hz=float(f[peak]) if amp[peak]>0 else None,resolution_hz=fs/n,segment_samples=n,excluded_samples=excluded,units=w["units"])

def time_frequency(w,nseg=128):
    t,x,fs,excluded=longest(w)
    if not isinstance(nseg,int) or not 32<=nseg<=512:raise ValueError("STFT window 32–512 samples")
    n=min(len(x),nseg)
    f,dt,p=spectrogram(x,fs=fs,window="hann",nperseg=n,noverlap=3*n//4,detrend="constant",scaling="density")
    peak=float(p.max());db=10*np.log10(np.maximum(p/max(peak,np.finfo(float).tiny),1e-10))
    return dict(f=f,elapsed_s=dt+(t[0]-w["t"][0]),relative_db=db,segment_samples=len(x),excluded_samples=excluded,bin_hz=fs/n,all_zero=peak==0)

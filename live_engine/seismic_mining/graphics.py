"""Shared CPU plots and static Google Earth chart assets."""
import numpy as np
import matplotlib.pyplot as plt
from obspy.imaging.beachball import beach
from live_engine.seismic_v10l.graphics import coast
from .signals import spectrum,time_frequency
from .review import tensor_components

def waveform(trace):
    f,a=plt.subplots(figsize=(9,3.4))
    a.plot(np.arange(len(trace["values"]))/trace["fs"],trace["values"],lw=.8,c="#235b8e")
    a.set(xlabel="Seconds from trace start",ylabel=trace["unit"],title=trace["id"]);a.grid(alpha=.2);f.tight_layout()
    return f
def fft(trace):
    f,a=plt.subplots(figsize=(9,3.4));x,y=spectrum(trace["values"],trace["fs"])
    a.plot(x,y,c="#176b78",lw=1);a.set(xlabel="Frequency (Hz)",ylabel="Amplitude (trace units)",title="Hann-window amplitude spectrum");a.grid(alpha=.2);f.tight_layout();return f
def spectro(trace,n=128):
    f,a=plt.subplots(figsize=(9,3.6));freq,t,p=time_frequency(trace["values"],trace["fs"],n)
    d=10*np.log10(np.maximum(p,np.finfo(float).tiny))
    hi=float(d.max());m=a.pcolormesh(t,freq,np.maximum(d,hi-80),shading="auto",cmap="viridis",vmin=hi-80,vmax=hi if hi>-3000 else hi+1)
    f.colorbar(m,ax=a,label="PSD (dB re trace units²/Hz)")
    a.set(xlabel="Seconds from trace start",ylabel="Frequency (Hz)",title="Spectrogram (80 dB display span)");f.tight_layout();return f
def tensor(values):
    c=tensor_components(values);f,a=plt.subplots(figsize=(4.5,4.2));a.add_collection(beach(c,xy=(0,0),width=2,facecolor="#277987",linewidth=1));a.set(xlim=(-1.2,1.2),ylim=(-1.2,1.2),aspect="equal",title="Normalized supplied tensor (USE)");a.axis("off");f.tight_layout();return f
def map_points(report,sites,history=None):
    f,a=plt.subplots(figsize=(8,6));coast(a)
    xs=[report["longitude"]];ys=[report["latitude"]]
    if history:
        hx=[r["lon"] for r in history];hy=[r["lat"] for r in history]
        xs+=hx;ys+=hy;a.scatter(hx,hy,s=35,c="#337da5",label="Archived USGS reported earthquakes")
    if sites:
        sx=[r["longitude"] for r in sites];sy=[r["latitude"] for r in sites]
        xs+=sx;ys+=sy;a.scatter(sx,sy,s=35,marker="s",c="#c48132",label="Operator-provided sites")
    a.scatter(report["longitude"],report["latitude"],marker="*",s=130,c="#a33d53",label="Reported event (not authenticated)")
    # Explicitly regional plotting; global span when coordinates are far apart.
    bounds=[max(-180,min(xs)-.7),min(180,max(xs)+.7),max(-90,min(ys)-.7),min(90,max(ys)+.7)]
    a.set(xlim=bounds[:2],ylim=bounds[2:],xlabel="Longitude (degrees)",ylabel="Latitude (degrees)",title="Reported locations — no causal attribution")
    a.legend(loc="best",fontsize=8);a.grid(alpha=.15);f.tight_layout();return f
def timeline(rows):
    from live_engine.seismic_v10j.evidence import utc
    f,a=plt.subplots(figsize=(9,3.5))
    v=[r for r in rows if r["mag"] is not None]
    a.scatter([utc(r["time_utc"]) for r in v],[r["mag"] for r in v],c="#246d8a")
    a.set(xlabel="Year (UTC)",ylabel="Reported magnitude (provider type)",title="Selected historical earthquake catalogue");a.grid(alpha=.2);f.autofmt_xdate();f.tight_layout();return f

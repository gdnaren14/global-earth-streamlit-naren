"""Ground-motion research metrics from calibrated acceleration in SI units.
Signals are assumed to be synchronized and uniformly sampled. No magnitude,
MMI, damage or safety classification is inferred.
"""
import csv, io, math
import numpy as np
from scipy import signal
from scipy.integrate import cumulative_trapezoid
from live_engine.seismic_v10b.motion import validate_trace,series,demo,G0
from live_engine.seismic_v10a.core import number

def three_axes(text):
    """Exact CSV: time_s,east_m_s2,north_m_s2,up_m_s2."""
    r=csv.DictReader(io.StringIO(text));cols=["time_s","east_m_s2","north_m_s2","up_m_s2"]
    if not set(cols)<=set(r.fieldnames or []):raise ValueError("Required columns: "+",".join(cols))
    rows=[]
    for i,row in enumerate(r):
        if i>=200000:raise ValueError("Maximum 200000 samples")
        rows.append([number(row[k]) for k in cols])
    if len(rows)<4:raise ValueError("At least four samples")
    t,*axes=np.array(rows).T
    for x in axes:validate_trace(t,x)
    return t,np.column_stack(axes)

def three_axis_metrics(t,enu):
    enu=np.asarray(enu,float)
    if enu.shape!=(len(t),3):raise ValueError("Expected synchronized E,N,U columns")
    for k in range(3):validate_trace(t,enu[:,k])
    p=np.max(np.abs(enu),axis=0)
    h=np.linalg.norm(enu[:,:2],axis=1);v=np.linalg.norm(enu,axis=1)
    return {"east_pga_m_s2":float(p[0]),"north_pga_m_s2":float(p[1]),"up_pga_m_s2":float(p[2]),
            "horizontal_resultant_peak_m_s2":float(h.max()),"three_axis_resultant_peak_m_s2":float(v.max())}

def sampling(t,x):
    t,x=validate_trace(t,x);return t,x,1/float(np.median(np.diff(t)))

def spectrum(t,x,window="hann"):
    """One-sided Fourier peak-amplitude spectrum; mean removed; coherent gain normalized."""
    t,x,fs=sampling(t,x)
    if window not in ("hann","boxcar"):raise ValueError("Unsupported window")
    w=signal.get_window(window,len(x),fftbins=True)
    y=np.abs(np.fft.rfft((x-np.mean(x))*w))/w.sum()
    if len(x)%2==0:y[1:-1]*=2
    else:y[1:]*=2
    return np.fft.rfftfreq(len(x),1/fs),y

def psd(t,x,nperseg=256):
    """Welch density, (m/s²)^2/Hz; 50% overlap, Hann window."""
    t,x,fs=sampling(t,x)
    if not isinstance(nperseg,int) or not 8<=nperseg<=len(t):raise ValueError("Segment size 8..trace length")
    return signal.welch(x,fs=fs,window="hann",nperseg=nperseg,noverlap=nperseg//2,detrend="constant",scaling="density")

def sta_lta(t,x,sta_seconds=.5,lta_seconds=5.,trigger=3.,release=1.5):
    """Causal trailing-window energy ratio, starts after a full LTA. Local triggers only."""
    t,x,fs=sampling(t,x)
    if not 0<sta_seconds<lta_seconds or not 0<release<trigger:raise ValueError("Require STA < LTA and 0 < release < trigger")
    ns,nl=round(sta_seconds*fs),round(lta_seconds*fs)
    if not 1<=ns<nl<=len(t):raise ValueError("Invalid window sample counts")
    s=np.r_[0.,np.cumsum(x*x)]
    ends=np.arange(nl,len(x)+1)
    a=(s[ends]-s[ends-ns])/ns;b=(s[ends]-s[ends-nl])/nl
    ratio=np.full(len(x),np.nan);ratio[nl-1:]=np.divide(a,b,out=np.zeros_like(a),where=b>0)
    intervals=[];start=None
    for i in range(nl-1,len(x)):
        if start is None and ratio[i]>=trigger:start=i
        elif start is not None and ratio[i]<=release:
            intervals.append((float(t[start]),float(t[i])));start=None
    if start is not None:intervals.append((float(t[start]),float(t[-1])))
    return ratio,intervals

def arias(t,x):
    """Arias intensity for one calibrated component in m/s."""
    t,x,_=sampling(t,x)
    cumulative=(np.pi/(2*G0))*cumulative_trapezoid(x*x,t,initial=0)
    return cumulative,float(cumulative[-1])

def duration(t,x,lower=.05,upper=.95):
    """Significant duration between fractions of cumulative Arias intensity."""
    if not 0<=lower<upper<=1:raise ValueError("Require 0 <= lower < upper <= 1")
    t,x,_=sampling(t,x);c,ia=arias(t,x)
    if ia<=0:raise ValueError("Significant duration undefined for zero-energy trace")
    def crossing(level):
        target=level*ia
        idx=int(np.searchsorted(c,target,side="left"))
        if idx==0:return float(t[0])
        if idx>=len(c):return float(t[-1])
        if c[idx]==c[idx-1]:return float(t[idx])
        return float(t[idx-1]+(target-c[idx-1])*(t[idx]-t[idx-1])/(c[idx]-c[idx-1]))
    a,b=crossing(lower),crossing(upper)
    return {"start_s":a,"end_s":b,"duration_s":b-a,"arias_m_s":ia}

def baseline_displacement(t,x,highpass_hz=.1):
    """Experimental, frequency-filter-dependent double integration.
    No attempt to recover permanent offset or calibrated absolute displacement."""
    t,x,fs=sampling(t,x)
    if len(t)<64 or not 0<highpass_hz<fs/2:raise ValueError("Need >=64 samples and cutoff below Nyquist")
    filt=signal.butter(2,highpass_hz,btype="highpass",fs=fs,output="sos")
    acc=signal.sosfiltfilt(filt,signal.detrend(x,type="linear"))
    vel=signal.sosfiltfilt(filt,cumulative_trapezoid(acc,t,initial=0))
    disp=signal.sosfiltfilt(filt,cumulative_trapezoid(vel,t,initial=0))
    return acc,vel,disp

def response_spectrum(t,x,periods,damping=.05):
    """Linear base-excited SDOF; zero initial state; lsim piecewise-linear input.
    Return peak relative displacement, pseudo velocity/acceleration and absolute acceleration.
    The maximum is taken only over the supplied record, so include an adequate tail.
    """
    t,x,fs=sampling(t,x)
    periods=np.asarray(periods,float)
    if periods.ndim!=1 or not 1<=len(periods)<=80 or not np.isfinite(periods).all() or np.any(periods<10/fs) or np.any(periods>60) or not 0<=damping<=.5:
        raise ValueError("1–80 finite periods >=10 samples and <=60 s; damping 0–0.5")
    if len(t)*len(periods)>2_000_000:raise ValueError("Response workload exceeds limit; shorten trace or period list")
    # validate_trace permits tiny jitter; lsim needs exact uniform sampling.
    if not np.allclose(np.diff(t),1/fs,rtol=1e-6,atol=1e-10):raise ValueError("Response spectrum requires strictly uniform sample interval")
    ts=np.arange(len(t))/fs;result=[]
    for period in periods:
        w=2*np.pi/period
        # x = [relative displacement, relative velocity].
        sys=signal.StateSpace([[0.,1.],[-w*w,-2*damping*w]],[[0.],[-1.]],np.eye(2),np.zeros((2,1)))
        _,_,state=signal.lsim(sys,U=x,T=ts,interp=True)
        sd=float(np.max(np.abs(state[:,0])))
        abs_acc=float(np.max(np.abs(-w*w*state[:,0]-2*damping*w*state[:,1])))
        result.append({"period_s":float(period),"sd_m":sd,"psv_m_s":float(w*sd),"psa_m_s2":float(w*w*sd),"absolute_acc_m_s2":abs_acc})
    return result

def synthetic_three_axis():
    t,e=demo();n=.6*np.roll(e,3);n[:3]=0.;u=.35*np.roll(e,5);u[:5]=0.
    return t,np.column_stack((e,n,u))

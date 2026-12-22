"""Signal analysis dashboards: read-only remote archive, explicit synthetic model."""
import os
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt
from .demo import client,event,FIX
from .signal import arrays,bandpass,sta_lta,guided_pick,spectrum,time_frequency
from .model import travel,locate,import_picks,local_magnitude
from .catalogue import compare,distance_km
from .exports import event_kml
from live_engine.seismic_v10f.schema import iso
from live_engine.seismic_v10f.client import GatewayClient
from live_engine.seismic_v10f.ui import guard,table,figure
from live_engine.seismic_v10d.sources import archive
from live_engine.seismic_v10d.cartography import draw_coastlines
from live_engine.seismic_v10g.exports import metrics_csv

def title(s):
    st.title(s);st.caption("Research only • Not an earthquake prediction, operational early warning, or official magnitude system.")

def source():
    choice=st.radio("Waveform source",["Bundled synthetic and historical examples","Configured remote gateway"])
    if choice.startswith("Bundled"):
        st.info("Fictional Karnataka event and historical ANMO recording. No live Karnataka ground motion.");return client(),True
    st.warning("Read-only snapshots, not a live stream. Keep private gateway and app restricted to authorized users.")
    url=os.getenv("SEISMIC_GATEWAY_URL");key=os.getenv("SEISMIC_READ_TOKEN")
    try:url=url or st.secrets.get("SEISMIC_GATEWAY_URL");key=key or st.secrets.get("SEISMIC_READ_TOKEN")
    except Exception:pass
    if not url or not key:st.info("Set SEISMIC_GATEWAY_URL and SEISMIC_READ_TOKEN in app secrets.");return None,False
    st.button("Refresh archived snapshot")
    return GatewayClient(url,key),False
def selected():
    c,demo=source()
    if not c:return None,None,demo
    d=c.stations();rows=[r for r in d["stations"] if r["latest"]]
    if not rows:st.info("No archived waveform available.");return None,None,demo
    by={r["station_id"]:r for r in rows};ids=list(by);default=ids.index("SYN-CHIKKAMAGALURU") if "SYN-CHIKKAMAGALURU" in ids else 0
    id=st.selectbox("Station / stream",ids,index=default,format_func=lambda i:by[i]["label"])
    w=c.latest(id)["packet"]
    st.write("Stream:",w["stream_id"],"•",w["source_kind"],"•",w["units"])
    st.caption("First sample "+iso(w["t"][0])+" • Last sample "+iso(w["t"][-1])+" • Gateway as-of "+iso(d["server_time"]))
    return id,w,demo
def plot_wave(ax,w,y=None,label="Recorded samples",color="#22677f"):
    t,x,fs,runs=arrays(w)
    for k,i in enumerate(runs):
        ax.plot(t[i]-t[0],(x if y is None else y)[i],lw=.8,label=label if k==0 else None,color=color,marker="." if len(i)==1 else None)
    ax.set(xlabel="Seconds since first sample",ylabel=w["units"]);ax.grid(alpha=.18)
def arrival_rows(e):
    return [dict(station_id=r["station_id"],phase=r["phase"],synthetic_truth_utc=iso(r["truth_epoch"]),guided_pick_utc=iso(r["pick_epoch"]),pick_error_ms=1000*r["error_s"],local_distance_km=r["distance_km"]) for r in e["arrivals"]]
def fitmap(e,p,fit,synthetic):
    fig,ax=plt.subplots(figsize=(8,5),layout="constrained");draw_coastlines(ax)
    by={r["station_id"]:r for r in p};a=list(by.values())
    for j,r in enumerate(a):
        ax.scatter(r["lon"],r["lat"],marker="^",s=50,color="#236b8b",label="Illustrative stations" if j==0 and synthetic else "Declared stations" if j==0 else None)
        ax.annotate(r["station_id"].replace("SYN-",""),(r["lon"],r["lat"]),xytext=(5,5),textcoords="offset points",fontsize=7)
    ax.scatter(fit["lon"],fit["lat"],s=120,marker="x",color="#b74032",label="Model fit")
    if synthetic:
        t=e["truth"];ax.scatter(t["lon"],t["lat"],s=130,marker="o",facecolors="none",edgecolors="#1b7651",label="Synthetic input")
    xs=[r["lon"] for r in a]+[fit["lon"]];ys=[r["lat"] for r in a]+[fit["lat"]]
    ax.set(xlim=(min(xs)-.1,max(xs)+.1),ylim=(min(ys)-.1,max(ys)+.1),xlabel="Longitude (°)",ylabel="Latitude (°)",title="Synthetic local source model" if synthetic else "Operator inputs — unverified model fit")
    ax.legend(loc="best");ax.grid(alpha=.2);return fig
def fit_display(e,p,fit,synthetic):
    a,b,c=st.columns(3);a.metric("Stations",fit["station_count"]);b.metric("Phase picks",fit["pick_count"]);c.metric("RMS time residual",f"{fit['rms_residual_s']:.4f} s")
    st.write("Model coordinates:",round(fit["lat"],5),round(fit["lon"],5),"• Model origin UTC:",iso(fit["origin_epoch"]))
    st.caption("Fixed depth, homogeneous velocities, no elevation/site/path correction. Residual is not location uncertainty.")
    if fit["review_required"]:st.warning("Geometry, residuals or fit bounds require review.")
    if synthetic:
        t=e["truth"];st.metric("Synthetic-only horizontal recovery error",f"{distance_km(t['lat'],t['lon'],fit['lat'],fit['lon'])*1000:.1f} m")
    figure(fitmap(e,p,fit,synthetic))
    rows=[dict(r,observed_epoch=iso(r["observed_epoch"]),predicted_epoch=iso(r["predicted_epoch"])) for r in fit["residuals"]];table(rows)
    st.caption("Weighted Jacobian condition: "+str(fit["condition"])+" • Boundary: "+str(fit["boundary"])+" • Multi-start ambiguity: "+str(fit["multi_start_ambiguity"]))
    if synthetic:
        q=dict(e,fit=fit);st.download_button("Download synthetic KML",event_kml(q),"synthetic_research_epicenter.kml","application/vnd.google-earth.kml+xml")

@guard
def filter_page():
    title("Seismic snapshot signal filtering");_,w,_=selected()
    if w is None:return
    ny=w["rate_hz"]/2
    low=st.number_input("Lower cutoff (Hz)",min_value=.0001,value=min(.8,ny*.1),format="%.4f")
    high=st.number_input("Upper cutoff (Hz)",min_value=.0001,value=min(15.,ny*.8),format="%.4f")
    mode=st.radio("Processing",["Causal","Offline zero phase"])
    q=bandpass(w,low,high,mode="causal" if mode=="Causal" else "zero_phase")
    fig,ax=plt.subplots(2,1,figsize=(9,5),layout="constrained")
    plot_wave(ax[0],w);ax[0].set_title("Input")
    plot_wave(ax[1],w,q["y"],"Filtered","#b97930");ax[1].set_title("Filtered, reset at gaps");figure(fig)
    st.write("Skipped samples:",q["skipped_samples"])
    st.caption("Causal filter may delay arrivals. Zero-phase uses future samples and is offline only; this page processes the latest snapshot, not a real-time stateful filter.")

@guard
def trigger_page():
    title("STA/LTA research event candidate detection");_,w,_=selected()
    if w is None:return
    a=st.number_input("STA duration (s)",.01,30.,.25,step=.05)
    b=st.number_input("LTA duration (s)",.02,120.,3.,step=.5)
    on=st.number_input("Trigger on",1.1,100.,4.);off=st.number_input("Trigger off",1.,99.,1.5)
    q=sta_lta(w,a,b,on,off);st.metric("Candidate threshold crossings",q["total_triggers"])
    fig,ax=plt.subplots(2,1,figsize=(9,5),layout="constrained")
    plot_wave(ax[0],w);t=np.array(w["t"])-w["t"][0]
    for r in arrays(w)[3]:ax[1].plot(t[r],q["ratio"][r],color="#98642d",lw=.8)
    ax[1].axhline(on,color="#ba4232",ls="--");ax[1].axhline(off,color="#308a61",ls="--");ax[1].set(ylabel="STA / LTA",xlabel="Seconds since first sample");figure(fig)
    table([dict(r,start=iso(r["start"]),end=iso(r["end"])) for r in q["triggers"]])
    st.caption("Warm-up required each contiguous segment. Candidate triggers include noise and artifacts; not confirmed earthquakes. Unclosed trigger ends at gap or snapshot end.")

def phase_page(phase):
    title(f"{phase}-wave guided arrival candidate");id,w,demo=selected()
    if w is None:return
    span=w["t"][-1]-w["t"][0];origin=w["t"][0]
    if span<3:st.info("Choose a longer continuous snapshot.");return
    truth=next((r["truth_epoch"] for r in event()["arrivals"] if demo and r["station_id"]==id and r["phase"]==phase),None)
    if truth is not None:
        start=truth-origin-.35;end=truth-origin+.8
        st.info("Synthetic truth-guided window (not blind phase identification).")
    else:start=max(1.,span*(.25 if phase=="P" else .5));end=min(span,start+2.)
    a=st.number_input("Search start, seconds after first sample",min_value=0.,max_value=float(span),value=float(start),format="%.3f")
    b=st.number_input("Search end, seconds after first sample",min_value=0.,max_value=float(span),value=float(end),format="%.3f")
    baseline=st.number_input("Baseline duration (s)",.1,30.,.7)
    sigma=st.number_input("MAD noise multiplier",2.,50.,6.)
    q=guided_pick(w,origin+a,origin+b,baseline,sigma,.04)
    fig,ax=plt.subplots(figsize=(9,3.5),layout="constrained");plot_wave(ax,w);ax.axvspan(a,b,alpha=.15,color="#e7b63c",label="Guided search")
    if q["candidate_utc_epoch"] is None:st.info("No candidate exceeded the chosen threshold.")
    else:
        st.metric("Candidate arrival UTC",iso(q["candidate_utc_epoch"]))
        ax.axvline(q["candidate_utc_epoch"]-origin,color="#b83d37",label="Candidate")
        if truth is not None:st.metric("Synthetic pick offset",f"{1000*(q['candidate_utc_epoch']-truth):.2f} ms")
    ax.legend();figure(fig);st.caption("Amplitude onset only. A single-component threshold crossing cannot establish a P or S phase without independent phase review.")

@guard
def p_page():phase_page("P")
@guard
def s_page():phase_page("S")

@guard
def arrival_page():
    title("Multi-station arrival comparison");e=event()
    st.info("Synthetic truth-guided arrival candidates for one constructed event, not an observed earthquake.")
    rows=arrival_rows(e);table(rows);st.download_button("Download synthetic picks and truth CSV",metrics_csv(rows),"synthetic_arrivals.csv","text/csv")
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    ids=list(dict.fromkeys(r["station_id"] for r in e["arrivals"]))
    for phase,c in (("P","#246b87"),("S","#c07937")):
        r=[x for x in e["arrivals"] if x["phase"]==phase]
        ax.scatter([x["pick_epoch"]-e["truth"]["origin_epoch"] for x in r],[ids.index(x["station_id"]) for x in r],label=phase,color=c)
    ax.set(yticks=list(range(len(ids))),yticklabels=[i.replace("SYN-","") for i in ids],xlabel="Seconds after synthetic origin",title="P/S candidate times");ax.grid(alpha=.2);ax.legend();figure(fig)

@guard
def travel_page():
    title("Homogeneous local travel-time model")
    depth=st.slider("Assumed fixed depth (km)",0.,50.,8.)
    vp=st.number_input("P speed (km/s)",2.,9.,6.);vs=st.number_input("S speed (km/s)",1.,8.,3.5)
    dist=st.slider("Epicentral distance (km)",0.,300.,25.)
    st.json(travel(dist,depth,vp,vs))
    d=np.linspace(0,300,301);r=[travel(i,depth,vp,vs) for i in d]
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for key,name in (("p_s","P"),("s_s","S"),("sp_s","S − P")):ax.plot(d,[x[key] for x in r],label=name)
    ax.set(xlabel="Local epicentral distance (km)",ylabel="Time (s)",title="Illustrative straight-ray paths");ax.legend();ax.grid(alpha=.18);figure(fig)
    st.caption("Constant velocity and level surface, straight rays. Not a Karnataka velocity model or global travel-time table.")

@guard
def location_page():
    title("Fixed-depth research epicenter estimation");e=event()
    u=st.file_uploader("Optional reviewed local picks CSV",type="csv")
    if u:
        if not st.checkbox("I have verified authorization, common event association, time synchronization and phase review"):return
        p=import_picks(u.getvalue());synthetic=False;st.warning("Operator-supplied inputs; results unverified, no KML export.")
    else:p=e["picks"];synthetic=True;st.info("Synthetic event with truth-guided candidates. No actual epicenter.")
    st.download_button("Download synthetic input template",(FIX/"synthetic_pick_input.csv").read_bytes(),"synthetic_pick_input.csv","text/csv")
    depth=st.slider("Fixed depth (km)",0.,50.,8.)
    vp=st.number_input("P velocity (km/s)",2.,9.,6.);vs=st.number_input("S velocity (km/s)",1.,8.,3.5)
    q=locate(p,depth,vp,vs);fit_display(e,p,q,synthetic)

@guard
def magnitude_page():
    title("Local magnitude calibration arithmetic")
    st.info("Illustrative or user-supplied same-distance Wood–Anderson displacement amplitude convention. No conversion from raw counts or acceleration.")
    amp=st.number_input("Calibrated trace amplitude A (mm)",min_value=.000000001,value=.1,format="%.9f")
    ref=st.number_input("Reference trace amplitude A₀ at the same distance (mm)",min_value=.000000001,value=.001,format="%.9f")
    corr=st.number_input("Declared station correction",min_value=-3.,max_value=3.,value=0.)
    if st.checkbox("Evaluate declared/calibrated amplitude ratio (research only)",value=True):
        st.metric("Illustrative ML arithmetic",f"{local_magnitude(amp,ref,corr):.3f}")
    st.latex(r"M_L=\log_{10}(A/A_0)+C")
    st.caption("A and A₀ must use the same Wood–Anderson amplitude convention and appropriate regional calibration. Default numbers are examples; no regional attenuation curve or physical calibration supplied, not official magnitude.")

@guard
def fft_page():
    title("Fourier amplitude spectrum");_,w,_=selected()
    if w is None:return
    q=spectrum(w);st.metric("Dominant non-DC frequency bin",f"{q['peak_hz']:.3f} Hz" if q["peak_hz"] is not None else "None")
    st.write("Resolution (Hz):",q["resolution_hz"],"• Excluded samples:",q["excluded_samples"])
    fig,ax=plt.subplots(figsize=(8,3.5),layout="constrained");ax.plot(q["f"],q["amplitude"],color="#236f88");ax.set(xlabel="Frequency (Hz)",ylabel=q["units"],title="Hann-window one-sided amplitude");ax.grid(alpha=.2);figure(fig)
    st.caption("Longest contiguous segment; mean removed; no signal or noise classification.")

@guard
def spectrogram_page():
    title("Seismic time-frequency visualization");_,w,_=selected()
    if w is None:return
    n=st.select_slider("FFT segment samples",options=[32,64,128,256,512],value=128)
    q=time_frequency(w,n);fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
    m=ax.pcolormesh(q["elapsed_s"],q["f"],q["relative_db"],shading="auto",cmap="viridis",vmin=-80,vmax=0);fig.colorbar(m,ax=ax,label="dB relative to segment maximum")
    ax.set(xlabel="Seconds since first sample",ylabel="Frequency (Hz)",title="Longest contiguous segment");figure(fig)
    st.write("Excluded samples:",q["excluded_samples"],"• Frequency bin (Hz):",q["bin_hz"])
    st.caption("Relative display, not calibrated absolute power. No phase classification or earthquake prediction.")

@guard
def catalogue_page():
    title("Regional earthquake catalogue comparison");a=archive("usgs_regional");e=event()
    st.info("Independent historical USGS archive. Synthetic event is not a catalogue event and no automatic association is performed.")
    st.json(a["meta"])
    radius=st.slider("Spatial search radius (km)",10,1000,300)
    days=st.slider("Maximum absolute time difference (days)",1,7300,3650)
    t=e["truth"];rows=compare(a["events"],t["lat"],t["lon"],t["origin_epoch"],radius,days)
    st.metric("Historical catalogue rows inside search filters",len(rows));table(rows)
    if not rows:st.info("No rows in this selected archive and filter; not proof of no seismicity.")
    st.caption("Reported magnitude type preserved. Distance/time filtering is descriptive and does not establish event identity.")

@guard
def console_page():
    title("Integrated earthquake research console");_,w,demo=selected()
    if w is None:return
    q=sta_lta(w);sp=spectrum(w)
    a,b=st.columns(2);a.metric("STA/LTA candidates",q["total_triggers"]);b.metric("Dominant non-DC bin",f"{sp['peak_hz']:.2f} Hz" if sp["peak_hz"] is not None else "None")
    fig,ax=plt.subplots(figsize=(9,3),layout="constrained");plot_wave(ax,w);figure(fig)
    if demo:
        e=event();st.subheader("Independent constructed regional event");st.info("Synthetic-only fit; not attributed to selected historical waveform.")
        fit_display(e,e["picks"],e["fit"],True)
    else:st.info("Remote snapshot diagnostics only. No automatic cross-station association, phase classification, magnitude, or epicenter.")

"""Streamlit pages: snapshot reader only; network acquisition is external CLI."""
import time
from pathlib import Path
from datetime import datetime,timezone
import numpy as np,pandas as pd,streamlit as st,matplotlib.pyplot as plt
from .stream import DATA,HOST,PORT,load_snapshot,Buffer,iso
from .analysis import time_frequency,calibrate,character,local_magnitude,paired_csv,correlation
from live_engine.seismic_v10d.sources import DATA as D,archive
from live_engine.seismic_v10d.ui import map_points
from live_engine.seismic_v10d.exports import kml_points
from live_engine.seismic_v10a.core import TOWNS,distance
from live_engine.seismic_v10c.groundmotion import three_axes,three_axis_metrics
ROOT=DATA.parents[1]
REF=D/"snapshots"
REPLAY=DATA/"fixtures/anmo_replay.json"
RUNTIME=DATA/"runtime/current.json"
WARNING="Research software only. Not an earthquake warning, prediction or site-safety system."
CMD="python -m scripts.collect_seismic_v10e --sid IU.ANMO.00.BHZ --duration 300"
def fail(e):st.error(f"{type(e).__name__}: {e}")
def plot(fig):st.pyplot(fig);plt.close(fig)
def tab(rows):st.dataframe(pd.DataFrame(rows),hide_index=True)
def source():
    mode=st.radio("Data source",["Historical ANMO replay","Local collector snapshot"])
    try:
        return load_snapshot(REPLAY if mode.startswith("Historical") else RUNTIME)
    except FileNotFoundError:st.warning("No local collector snapshot. Start the CLI on the same host.");return None
    except Exception as e:fail(e);return None
def provenance(d):
    if d["kind"]=="historical_replay":st.info("Historical IU.ANMO waveform • January 1, 2025, New Mexico, USA. Receipt times simulated; NOT live Karnataka data.")
    else:
        st.warning("Collector snapshot. Receiving status is the collector's last report, not a guarantee of ongoing uptime.")
        st.caption("Published UTC: "+d["published_utc"])
        age=time.time()-datetime.fromisoformat(d["published_utc"].replace("Z","+00:00")).timestamp()
        if abs(age)>60:st.warning("Snapshot publication clock differs from current time by more than 60 seconds; may be stale.")
        if d.get("error"):st.error(d["error"])
    st.caption(f'{d["sid"]} | {d["kind"]} | {d["status"]} | {d["source"]}')
def wave(d):
    t=np.asarray(d["t"]);x=np.asarray(d["x"])
    if len(t)<2:st.info("No waveform or fewer than two samples.");return
    fig,ax=plt.subplots(figsize=(10,3.4),layout="constrained")
    cut=np.flatnonzero(np.diff(t)*d["rate"]>1.005)+1
    for ix in np.split(np.arange(len(t)),cut):
        ax.plot(t[ix]-t[0],x[ix],color="#217a8a",lw=.85,marker="." if len(ix)==1 else None)
    ax.set(xlabel="Seconds from oldest retained sample",ylabel="Digital counts",title=d["sid"]);ax.grid(alpha=.2);plot(fig)
def status_page():
    st.title("SeedLink connectivity")
    st.warning(WARNING)
    st.write("EarthScope: "+HOST+":"+str(PORT)+" — SeedLink v3 TCP (unencrypted). No credentials in the collector.")
    st.code(CMD,language="bash")
    st.code("python -m scripts.collect_seismic_v10e --replay",language="bash")
    st.caption("One exact NSLC; direct socket access required. Separate collector process, maximum session 60 minutes. No automatic reconnect.")
    p=DATA/"fixtures/network_probe.json"
    if p.exists():st.json(__import__("json").loads(p.read_text()))
    if RUNTIME.exists():
        try:
            d=load_snapshot(RUNTIME);provenance(d);tab([d["metrics"]])
        except Exception as e:fail(e)
    else:st.info("No running collector snapshot available.")
    st.link_button("EarthScope documentation","https://docs.earthscope.org/service/seedlink")
def stream_page():
    st.title("Continuous seismogram viewer")
    st.caption("Local snapshot refresh only. No per-browser network acquisition.")
    mode=st.radio("Source",["Historical ANMO replay","Local collector snapshot"])
    auto=st.checkbox("Refresh local view every 5 seconds",value=False)
    @st.fragment(run_every="5s" if auto and mode.startswith("Local") else None)
    def render():
        try:
            d=load_snapshot(REPLAY if mode.startswith("Historical") else RUNTIME);provenance(d);wave(d)
            st.metric("Retained samples",len(d["x"]));st.metric("Internal missing samples",d["missing_internal"])
            if d["kind"]=="seedlink_capture":
                age=(time.time()-datetime.fromisoformat(d["published_utc"].replace("Z","+00:00")).timestamp())
                st.write(f"Snapshot publication age: {age:.1f} s (local clock).")
        except FileNotFoundError:st.warning("Start local collector or use the labelled historical replay.")
        except Exception as e:fail(e)
    render()
def buffering_page():
    st.title("Streaming buffer diagnostics")
    d=source()
    if d:
        provenance(d);tab([d["metrics"]]);st.metric("Retained samples",len(d["x"]));st.metric("Missing internal samples",d["missing_internal"]);wave(d)
    st.subheader("Synthetic gap and conflict demonstration")
    if st.checkbox("Run synthetic buffer example"):
        b=Buffer("XX.TEST.00.BHZ",5)
        for seq,start,val in [(1,0,[1,2]),(2,3,[4,5]),(3,1,[2,3]),(4,1,[8])]:
            b.push(dict(sid=b.sid,seq=seq,start=1700000000+start,rate=1,values=val),1700000020)
        e=b.snapshot("historical_replay","synthetic demonstration","synthetic",now=1700000020)
        tab([e["metrics"]]);st.caption("Late sample fills the gap; conflicting sample is counted and first value retained.")
def latency_page():
    st.title("Station packet-age monitoring")
    st.caption("Receipt-clock UTC minus last sample UTC; not one-way network transit time. Negative ages can arise from clock disagreement.")
    d=source()
    if not d:return
    provenance(d);v=np.asarray(d["latency_seconds"],float)
    if not len(v):st.info("No receipt samples.");return
    st.metric("Median packet age (seconds)",f"{np.median(v):.3f}")
    st.metric("95th percentile (seconds)",f"{np.percentile(v,95):.3f}")
    if d["kind"]=="historical_replay":st.warning("All arrival times here were simulated. Values cannot be used as service latency measurements.")
    fig,ax=plt.subplots(figsize=(8,3),layout="constrained");ax.plot(np.arange(len(v))+1,v,"o-",color="#2c8394");ax.set(xlabel="Retained packet index",ylabel="Signed age (s)");ax.grid(alpha=.2);plot(fig)
def spectrogram_page():
    st.title("Seismic spectrogram")
    d=source()
    if not d:return
    provenance(d)
    try:
        n=st.select_slider("Window sample count",[64,128,256,512,1024],value=256)
        f,t,p=time_frequency(d,n);fig,ax=plt.subplots(figsize=(9,4.2),layout="constrained")
        z=10*np.log10(np.maximum(p,1e-20));m=ax.pcolormesh(t,f,z,shading="auto",cmap="magma");fig.colorbar(m,ax=ax,label="dB re 1 count²/Hz")
        ax.set(xlabel="Elapsed time (s)",ylabel="Frequency (Hz)",title="Hann-window spectral density, 50% overlap");plot(fig)
    except Exception as e:fail(e)
def calibration_page():
    st.title("Instrument-response calibration")
    st.warning("Research response removal only. Use verified metadata for the exact NSLC, sample rate and epoch. Filter and taper affect the output; this is not an instrument certification.")
    mode=st.radio("Input",["Historical ANMO recording","Upload matching MiniSEED and StationXML"])
    if mode.startswith("Historical"):
        raw=(REF/"anmo_historical.mseed").read_bytes();xml=(REF/"anmo_station.xml").read_bytes();st.info("Historical New Mexico waveform and matching provider response metadata.")
    else:
        m=st.file_uploader("MiniSEED",type=["mseed","miniseed"]);x=st.file_uploader("StationXML",type=["xml"])
        if not m or not x:return
        raw=m.getvalue();xml=x.getvalue()
    output=st.selectbox("Response output",["VEL","DISP","ACC"])
    cols=st.columns(4);flt=tuple(c.number_input("f"+str(i+1)+" Hz",min_value=.0001,value=v,format="%.4f") for i,(c,v) in enumerate(zip(cols,[.02,.05,10.,15.])))
    try:
        if mode.startswith("Historical") or st.button("Remove response"):
            r=calibrate(raw,xml,output,flt);fig,ax=plt.subplots(figsize=(9,3),layout="constrained");ax.plot(r["t"],r["x"],c="#1f7591",lw=.8);ax.set(xlabel="Elapsed (s)",ylabel=r["units"],title="Filtered response-corrected trace");plot(fig)
            st.json({k:v for k,v in r.items() if k not in ("t","x")})
            st.download_button("Download corrected trace",pd.DataFrame({"elapsed_s":r["t"],"corrected_value":r["x"],"unit":r["units"]}).to_csv(index=False),"corrected_trace.csv")
    except Exception as e:fail(e)
def triaxial_page():
    st.title("Triaxial ground motion")
    st.warning("Synchronized calibrated E/N/U acceleration must be in m/s² and share the same sampling/time base. No transformation from raw digital counts.")
    u=st.file_uploader("Calibrated ENU CSV",type=["csv"])
    if u:
        if len(u.getvalue())>5_000_000:st.error("Upload too large");return
        text=u.getvalue().decode("utf-8-sig");st.caption("User-provided calibration; not independently verified.")
    else:text=(ROOT/"data/seismic_v10c/fixtures/three_axis_synthetic.csv").read_text();st.info("Synthetic ENU acceleration; not measured Karnataka motion.")
    try:
        t,x=three_axes(text);m=three_axis_metrics(t,x)
        fig,ax=plt.subplots(3,1,sharex=True,figsize=(9,5),layout="constrained")
        for i,n in enumerate(["East","North","Up"]):ax[i].plot(t,x[:,i],lw=.8);ax[i].set_ylabel(n+" (m/s²)")
        ax[-1].set_xlabel("Elapsed time (s)");plot(fig);tab([m])
    except Exception as e:fail(e)
def regional_station_page():
    st.title("Regional seismic station network map")
    d=archive("stations_regional");rows=[r for r in d["stations"] if r["kind"]=="provider metadata"]
    town=st.selectbox("Town",list(TOWNS));r=[dict(e,distance_km=round(distance(TOWNS[town],(e["lat"],e["lon"])),2)) for e in rows]
    st.caption("Metadata epochs from EarthScope only; synthetic-labelled records excluded. Distance is surface great-circle distance, not detection capability.")
    plot(map_points(r,station=True));tab(r);st.json(d["meta"])
    st.download_button("Download KML",kml_points(r,"Regional station metadata — no uptime inference",True),"regional_stations.kml")
def shape_page():
    st.title("Seismic waveform shape classification")
    st.caption("Simple amplitude-shape features (centred signal). Heuristic crest factor ≥6 = impulsive-like. Not a trained earthquake/noise classifier and cannot establish a seismic event.")
    d=source()
    if d:
        provenance(d)
        try:tab([character(d)]);wave(d)
        except Exception as e:fail(e)
def magnitude_page():
    st.title("Local magnitude calculation")
    st.warning("A raw MiniSEED count, PGA or unspecified distance is not a Richter reading. Requires Wood–Anderson equivalent amplitudes and externally validated regional reference/attenuation and station correction.")
    a=st.number_input("Wood–Anderson zero-to-peak amplitude A (mm)",min_value=.000001,value=1.,format="%.6f")
    a0=st.number_input("Regional reference amplitude A₀ (mm)",min_value=.000001,value=.01,format="%.6f")
    c=st.number_input("Validated station correction (magnitude units)",value=0.)
    agree=st.checkbox("I am using compatible amplitudes and an externally validated regional calibration")
    if st.button("Calculate research ML"):
        try:st.metric("ML (research calculation)",f"{local_magnitude(a,a0,c,agree):.3f}")
        except Exception as e:fail(e)
def gnss_page():
    st.title("GNSS and seismic correlation")
    st.warning("Descriptive paired-bin correlation, not evidence of causation or earthquake prediction. GNSS displacement is not seismic displacement.")
    u=st.file_uploader("CSV: time_utc, gnss_e_mm, seismic_metric",type=["csv"])
    if u:raw=u.getvalue();st.caption("User-provided synchronized bins.")
    else:raw=(DATA/"fixtures/gnss_seismic_synthetic.csv").read_bytes();st.info("Synthetic paired series with artificial lag, not live GNSS.")
    try:
        t,g,x=paired_csv(raw);ml=min(30,len(t)-8)
        lag=st.slider("Maximum lag bins",0,ml,min(5,ml)) if ml else 0
        r=correlation(g,x,lag)
        fig,ax=plt.subplots(figsize=(8,3.2),layout="constrained");ax.plot([z["lag_bins"] for z in r],[np.nan if z["pearson_r"] is None else z["pearson_r"] for z in r],"o-");ax.set(xlabel="GNSS lag relative to seismic metric (bins)",ylabel="Pearson r",ylim=(-1.05,1.05));ax.grid(alpha=.2);plot(fig);tab(r)
    except Exception as e:fail(e)
def console_page():
    st.title("Regional seismic monitoring console")
    st.warning(WARNING)
    d=source()
    if d:
        provenance(d);c=st.columns(3);c[0].metric("Packets",d["metrics"]["packets"]);c[1].metric("Retained samples",len(d["x"]));c[2].metric("Missing internal samples",d["missing_internal"]);wave(d)
    stations=archive("stations_regional");rows=[x for x in stations["stations"] if x["kind"]=="provider metadata"]
    st.subheader("Southern India station metadata");plot(map_points(rows,station=True));st.caption("Not an active station registry. Local calibrated station telemetry is not verified.")
    usgs=archive("usgs_recent");st.subheader("Last published USGS rolling catalogue");st.metric("Returned records",len(usgs["events"]));st.json(usgs["meta"]);st.caption("Empty query does not prove no activity.")

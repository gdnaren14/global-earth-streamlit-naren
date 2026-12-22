"""Streamlit user interface: native widgets and CPU-rendered scientific plots."""
from datetime import datetime,timedelta
from io import StringIO
import csv,json,hashlib
import numpy as np
import matplotlib.pyplot as plt
import streamlit as st
from live_engine.seismic_v10a.core import UTC,REGION,TOWNS,iso,timestamp
from live_engine.seismic_v10a.providers import ROOT
from live_engine.seismic_v10a.kml import make_kml
from .groundmotion import *
from .shakemap import fetch_event_grid,parse_grid,sample_grid
from .regional import station_motion,phase_picks,associate,points_kml
from .history import snapshots,create_db,source_list,query,csv_export
DATA=ROOT/"data/seismic_v10c"
NOTICE="Research and education only. Not an alert, forecast, building design spectrum or engineering safety assessment."
def heading(text):
    st.title(text);st.caption(NOTICE)
def upload(label,types=("csv",)):
    f=st.file_uploader(label,type=list(types))
    if f is None:return None
    if f.size>5_000_000:raise ValueError("Maximum 5 MB")
    return f.getvalue().decode("utf-8-sig")
def scientific_plot(x,ys,xlabel,ylabel,vertical=(),logx=False,logy=False):
    fig,ax=plt.subplots(figsize=(9.5,4.1),layout="constrained")
    for label,y in ys:ax.plot(x,y,label=label,lw=1.2)
    for at,label in vertical:ax.axvline(at,color="#cc7733",ls="--",label=label)
    ax.set(xlabel=xlabel,ylabel=ylabel)
    if logx:ax.set_xscale("log")
    if logy:ax.set_yscale("log")
    ax.grid(alpha=.25)
    if len(ys)>1 or vertical:ax.legend(loc="best")
    st.pyplot(fig);plt.close(fig)
def one_trace():
    source=st.radio("Data source",["Synthetic demonstration","Imported calibrated acceleration CSV"])
    if source.startswith("Synthetic"):
        st.warning("SIMULATED — not an observed earthquake.");return demo()
    text=upload("Required columns: time_s,acc_m_s2")
    if text is None:return None
    note=st.text_input("Instrument/channel, units, calibration and processing provenance")
    if not note.strip():st.info("Document provenance to continue.");return None
    st.warning("USER-IMPORTED — verify calibration and processing independently.")
    return series(text,"acc_m_s2")
def download_csv(name,cols,rows):
    io=StringIO();w=csv.writer(io);w.writerow(cols);w.writerows(rows)
    st.download_button("Download CSV",io.getvalue(),name,"text/csv")
def axes_page():
    heading("Three-axis acceleration")
    mode=st.radio("Input",["Synthetic demonstration","Synchronized calibrated ENU CSV"])
    try:
        if mode.startswith("Synthetic"):
            t,enu=synthetic_three_axis();st.warning("SIMULATION — no observed station data.")
        else:
            text=upload("time_s,east_m_s2,north_m_s2,up_m_s2")
            if not text:return
            source=st.text_input("Station, orientation, calibration and channel provenance")
            if not source:return
            t,enu=three_axes(text);st.warning("Imported samples; independently verify synchronization and orientation.")
        st.json(three_axis_metrics(t,enu))
        scientific_plot(t,[(a,enu[:,i]) for i,a in enumerate(["East","North","Up"])],"Elapsed time (s)","Acceleration (m/s²)")
        st.caption("Resultant peaks are maxima of simultaneous vector norms, not the norm of separate component peak values.")
        download_csv("three_axis_acceleration.csv",["time_s","east_m_s2","north_m_s2","up_m_s2"],np.c_[t,enu])
    except Exception as e:st.error(str(e))
def spectral_page(kind):
    heading("Fourier amplitude spectrum" if kind=="FFT" else "Welch power spectral density")
    try:
        trace=one_trace()
        if trace is None:return
        t,x=trace
        if kind=="FFT":
            f,y=spectrum(t,x,st.selectbox("Window",["hann","boxcar"]))
            ylabel="Peak amplitude (m/s²)"
            st.caption("Mean-removed, coherent-gain-normalized one-sided spectrum. Peak amplitude is accurate for bin-centred tones; spectral leakage can occur.")
        else:
            if len(t)<8:raise ValueError("Welch requires at least eight samples")
            n=st.number_input("Samples per segment",min_value=8,max_value=len(t),value=min(256,len(t)),step=1)
            f,y=psd(t,x,int(n));ylabel="PSD ((m/s²)²/Hz)"
            st.caption("Hann-windowed, 50% overlap; constant detrend. Integrated PSD estimates variance, not earthquake magnitude.")
        scientific_plot(f,[("Spectrum",y)],"Frequency (Hz)",ylabel)
        download_csv(kind.lower()+"_spectrum.csv",["frequency_hz","peak_amplitude_m_s2" if kind=="FFT" else "psd_m2_s4_per_hz"],zip(f,y))
    except Exception as e:st.error(str(e))
def detector_page():
    heading("STA/LTA candidate detection")
    try:
        a=one_trace()
        if a is None:return
        t,x=a; span=t[-1]-t[0]
        sta=st.number_input("STA window seconds",min_value=.01,value=.5)
        lta=st.number_input("LTA window seconds",min_value=.02,value=5.)
        trigger=st.number_input("Trigger threshold",min_value=.1,value=3.)
        release=st.number_input("Release threshold",min_value=.01,value=1.5)
        r,groups=sta_lta(t,x,sta,lta,trigger,release)
        st.metric("Local trigger intervals",len(groups))
        scientific_plot(t,[("Energy ratio",r),("Trigger level",np.full(len(t),trigger)),("Release level",np.full(len(t),release))],"Elapsed seconds","STA/LTA")
        st.dataframe([{"start_s":a,"end_s":b} for a,b in groups])
        st.caption("Nonseismic noise can trigger this detector. Requires analyst review, network validation and phase information.")
    except Exception as e:st.error(str(e))
def energy_page(kind):
    heading("Arias intensity" if kind=="Arias" else "Significant shaking duration")
    try:
        tr=one_trace()
        if tr is None:return
        t,x=tr;c,ia=arias(t,x)
        st.metric("Single-component Arias intensity",f"{ia:.6g} m/s")
        lines=[]
        if kind!="Arias":
            d=duration(t,x);st.metric("D5–95",f"{d['duration_s']:.3f} s")
            lines=[(d["start_s"],"5%"),(d["end_s"],"95%")]
        scientific_plot(t,[("Cumulative Arias intensity",c)],"Elapsed time (s)","Arias intensity (m/s)",lines)
        download_csv("arias_intensity.csv",["time_s","cumulative_arias_m_s"],zip(t,c))
    except Exception as e:st.error(str(e))
def response_page():
    heading("Elastic SDOF response spectrum")
    try:
        tr=one_trace()
        if tr is None:return
        t,x=tr
        fs=1/np.median(np.diff(t))
        damping=st.slider("Damping ratio (%)",0,30,5)/100
        minp=max(10/fs*1.001,.15)
        if minp>60:raise ValueError("Sample interval too long for supported periods")
        maxp=st.number_input("Maximum oscillator period (s)",min_value=float(minp),max_value=60.,value=max(minp,4.))
        n=st.slider("Number of periods",8,60,32)
        signature=hashlib.sha256(t.tobytes()+x.tobytes()+repr((minp,maxp,n,damping)).encode()).hexdigest()
        if st.button("Calculate spectrum"):
            st.session_state["response_v10c"]=(signature,response_spectrum(t,x,np.geomspace(minp,maxp,n),damping),damping,float(t[-1]-t[0]))
        if st.session_state.get("response_v10c",(None,))[0]==signature:
            _,rows,d,span=st.session_state["response_v10c"]
            st.caption(f"Last calculation: damping {100*d:g}%; elapsed record {span:g} s. Recalculate after changing input or settings.")
            scientific_plot([r["period_s"] for r in rows],[("Pseudo acceleration",[r["psa_m_s2"] for r in rows]),("Absolute acceleration",[r["absolute_acc_m_s2"] for r in rows])],"Oscillator period (s)","Spectral acceleration (m/s²)",logx=True)
            st.dataframe(rows)
            download_csv("response_spectrum.csv",list(rows[0]),[list(r.values()) for r in rows])
        st.caption("Linear base-excited oscillator, initial rest, piecewise-linear acceleration history. Peak over supplied record only; include adequate decay tail. Not a code-prescribed design spectrum.")
    except Exception as e:st.error(str(e))
def displacement_page():
    heading("Experimental ground displacement")
    try:
        tr=one_trace()
        if tr is None:return
        t,x=tr;hp=st.number_input("High-pass cutoff (Hz)",min_value=.001,value=.1,format="%.3f")
        a,v,d=baseline_displacement(t,x,hp)
        st.warning("Experimental filtered estimate; integration drift and cutoff dependence. Does not recover permanent tectonic offset.")
        scientific_plot(t,[("Filtered displacement",d)],"Elapsed time (s)","Displacement (m)")
        st.metric("Peak absolute filtered displacement",f"{np.max(abs(d)):.6g} m")
        download_csv("experimental_displacement.csv",["time_s","filtered_acc_m_s2","filtered_vel_m_s","filtered_disp_m"],zip(t,a,v,d))
    except Exception as e:st.error(str(e))
def geo_plot(lon,lat,v,unit,title,regional=False):
    fig,ax=plt.subplots(figsize=(9,6),layout="constrained")
    p=ax.scatter(lon,lat,c=v,s=8 if len(lon)>100 else 70,cmap="viridis",edgecolors="none")
    fig.colorbar(p,ax=ax,label=unit)
    if regional:
        for name,(y,x) in TOWNS.items():
            ax.scatter(x,y,marker="x",c="black",s=48)
            ax.annotate(name,(x,y),xytext=(4,4),textcoords="offset points",fontsize=8)
    ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",title=title)
    ax.set_aspect("equal",adjustable="datalim");ax.grid(alpha=.2)
    st.pyplot(fig);plt.close(fig)
    st.caption("Coordinate plot — no street or geological basemap; no interpolation of station values.")
@st.cache_data(ttl=900,show_spinner=False)
def usgs_query(eid):return fetch_event_grid(eid)
def shakemap_page():
    heading("USGS ShakeMap grid explorer")
    mode=st.radio("Source",["Bundled historical USGS example (California)","USGS event ID query"])
    try:
        if mode.startswith("Bundled"):
            meta=json.loads((DATA/"snapshots/historical_shakemap_metadata.json").read_text())
            g=parse_grid((DATA/"snapshots/historical_shakemap_grid.xml.zip").read_bytes())
            st.warning("Historical California event; not Karnataka and not current shaking.")
        else:
            eid=st.text_input("USGS ComCat event ID")
            if st.button("Fetch available ShakeMap"):
                st.session_state.pop("shake_v10c",None)
                st.session_state["shake_v10c"]=(eid,usgs_query(eid))
            stored=st.session_state.get("shake_v10c")
            if stored is None or stored[0]!=eid:return
            meta,g=stored[1]
            if meta is None:st.info("No ShakeMap product listed for this USGS event. No values inferred.");return
        st.json(meta);st.write(f"Grid contains {g['rows']:,} source nodes; version {g['grid_version']}.")
        key=st.selectbox("Published field",list(g["fields"]))
        lon,lat,val,unit=sample_grid(g,key,10000)
        if not len(val):st.warning("No finite node values");return
        geo_plot(lon,lat,val,unit,key+" • published ShakeMap grid (sampled)")
        st.caption("USGS ShakeMap approximate shaking values; may be based on observations and models, not measured at each node. Do not assess site or structural safety.")
        rows=[{"lat":float(y),"lon":float(x),"value":float(v)} for x,y,v in zip(lon,lat,val)]
        st.download_button("Download sampled grid KML",points_kml("ShakeMap "+key,rows,"value",unit,json.dumps(meta)+"; sampled nodes; modeled/observational mixture."),"shakemap_grid.kml")
    except Exception as e:st.error(type(e).__name__+": "+str(e))
def region_page():
    heading("Regional observed-station ground motion")
    mode=st.radio("Source",["Synthetic map demonstration","Imported calibrated station peaks"])
    try:
        if mode.startswith("Synthetic"):
            txt=(DATA/"fixtures/stations_synthetic.csv").read_text();source="SIMULATED station values — not actual sites or measurements."
        else:
            txt=upload("station_id, latitude, longitude, event_id, window_start_utc, window_end_utc, component, pga_m_s2, pgv_m_s, source")
            if not txt:return
            source="User-imported station peaks; verify response, component and provenance."
        rows=station_motion(txt);st.warning(source)
        key=st.selectbox("Metric",["pga_m_s2","pgv_m_s"]);unit="m/s²" if key=="pga_m_s2" else "m/s"
        st.caption(f"Event/window: {rows[0]['event_id']} | {rows[0]['window_start_utc']} — {rows[0]['window_end_utc']} | {rows[0]['component']}")
        geo_plot([r["lon"] for r in rows],[r["lat"] for r in rows],[r[key] for r in rows],unit,"Discrete station points",regional=True)
        st.dataframe(rows)
        st.download_button("Download station-point KML",points_kml("Station peaks",rows,key,unit,source),"station_peaks.kml")
    except Exception as e:st.error(str(e))
def association_page():
    heading("Multi-station phase coincidence")
    mode=st.radio("Source",["Synthetic demonstration","Imported phase picks"])
    try:
        if mode.startswith("Synthetic"):
            txt=(DATA/"fixtures/picks_synthetic.csv").read_text();st.warning("Synthetic arrivals / station IDs, not observations.")
        else:
            txt=upload("station_id,latitude,longitude,phase,arrival_utc,source")
            if not txt:return
            st.warning("User-supplied phase picks; not independently verified.")
        picks=phase_picks(txt)
        phase=st.selectbox("Phase",["P","S"])
        w=st.slider("Fixed coincidence window (s)",1,120,25)
        n=st.slider("Minimum distinct stations",2,10,3)
        km=st.slider("Max pairwise station separation (km)",10,1000,250)
        groups=associate(picks,w,n,km,phase)
        st.metric("Candidate coincidence groups",len(groups))
        st.dataframe([{k:v for k,v in g.items() if k!="picks"} for g in groups])
        st.json(groups)
        st.caption("Heuristic fixed-window time coincidences, not validated phase association, origin time, magnitude, hypocentre or alert. Nearby noise can also produce groups.")
    except Exception as e:st.error(str(e))
def history_page():
    heading("Karnataka source-separated historical archive")
    try:
        with create_db(snapshots()) as db:
            src=source_list(db)
            if not src:st.info("No provider snapshots available");return
            st.dataframe(src)
            provider=st.selectbox("Select one source", [s["provider"] for s in src])
            end=timestamp(next(s["retrieved_utc"] for s in src if s["provider"]==provider))
            a=st.date_input("Start date UTC",(end-timedelta(days=30)).date())
            b=st.date_input("End date UTC",end.date())
            radius=st.slider("Radius around Western Karnataka (km)",25,500,150)
            rows=query(db,provider,datetime.combine(a,datetime.min.time(),UTC),datetime.combine(b+timedelta(days=1),datetime.min.time(),UTC),REGION,radius)
            st.metric("Matching archived provider reports",len(rows))
            st.dataframe(rows)
            if rows:
                counts={}
                for r in rows:
                    k=r["time_utc"][:7];counts[k]=counts.get(k,0)+1
                import pandas as pd
                st.bar_chart(pd.DataFrame({"month":list(counts),"reports":list(counts.values())}),x="month",y="reports")
            st.caption("Frozen archived source snapshots from V1.0B, not comprehensive historical catalogue. Use page 176 for fresh historical queries. No cross-provider summation and no claim that missing events did not occur.")
            st.download_button("Download archive CSV",csv_export(rows),"historical_archive.csv")
            if (DATA/"snapshots/regional_catalogue.sqlite").exists():st.download_button("Download archived SQLite database",(DATA/"snapshots/regional_catalogue.sqlite").read_bytes(),"regional_catalogue.sqlite")
            st.download_button("Download archive KML",make_kml(rows,description=provider+" archived provider reports; bounded snapshot."),"historical_archive.kml")
    except Exception as e:st.error(str(e))

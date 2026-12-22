"""Regional catalogue, scientific signal, and station pages; SVG plots."""
from datetime import datetime,timedelta
from pathlib import Path
from io import StringIO
import csv,json
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from live_engine.seismic_v10a.core import UTC,IST,REGION,TOWNS,iso,timestamp,select,density
from live_engine.seismic_v10a.providers import ROOT,parse_manual_catalogue,line_features
from live_engine.seismic_v10a.kml import make_kml
from live_engine.seismic_v10a.ui import plot_map
from .catalogues import *
from .motion import *
from .response import from_files,from_earthscope
DATA=ROOT/"data/seismic_v10b"
NOTICE="Research visualization. Not a prediction, ShakeMap, emergency alert or ground motion measurement from an epicentre catalogue."
def title(s):
    st.title(s);st.caption(NOTICE)
def upload_text(name,types=("csv",),key=None):
    f=st.file_uploader(name,type=list(types),key=key)
    if f is None:return None
    if f.size>5_000_000:raise ValueError("File exceeds 5 MB")
    return f.getvalue().decode("utf-8-sig")
def kml_button(data,name,**kw):
    st.download_button("Download Google Earth KML",make_kml(data,**kw),name,"application/vnd.google-earth.kml+xml")
def plot_series(t,curves,unit,picks=None):
    fig=go.Figure()
    for name,x in curves:fig.add_trace(go.Scatter(x=t,y=x,mode="lines",name=name))
    if picks:
        for k,v in picks:fig.add_vline(x=v,line_dash="dash",annotation_text=k)
    fig.update_layout(xaxis_title="Elapsed time (s)",yaxis_title=unit,height=430)
    st.plotly_chart(fig,use_container_width=True)
def csv_bytes(t,x,column):
    s=StringIO();w=csv.writer(s);w.writerow(["time_s",column]);w.writerows(zip(t,x));return s.getvalue()
@st.cache_data(ttl=900,show_spinner=False)
def get_catalogue(provider):
    try:return source_snapshot(provider),"Fetched from provider",None
    except Exception as e:
        try:return load_snapshot(provider),"ARCHIVE fallback (not current)",type(e).__name__+": "+str(e)[:180]
        except Exception:return None,"Unavailable",type(e).__name__+": "+str(e)[:180]
def provider_view(provider):
    title(provider+" regional seismic catalogue")
    if provider=="NCS":
        st.info("Public HTML adapter; bounded prefix, not a documented API. Default coverage and complete detection are unknown. Magnitude scale unspecified unless separately documented.")
    else:
        st.info("FDSN event reports from the South India query box (8–19°N, 72–81°E). Provider event classes may be unspecified; do not interpret counts as all earthquakes.")
    center_name=st.selectbox("Region centre",["Western Karnataka"]+list(TOWNS))
    center=REGION if center_name=="Western Karnataka" else TOWNS[center_name]
    radius=st.slider("Radius (km)",25,500,150,25)
    window=st.selectbox("Window",["Today (IST)","Past 24 hours","Past 7 days","Past 30 days"])
    auto=st.checkbox("Refresh every 15 minutes while page open",value=True)
    if st.button("Refresh"): get_catalogue.clear()
    @st.fragment(run_every="15m" if auto else None)
    def panel():
        data,state,error=get_catalogue(provider)
        if data is None:st.error("Provider unavailable: "+str(error));return
        st.write(state+" • retrieved UTC "+data["retrieved_utc"])
        if error:st.warning(error)
        if (datetime.now(UTC)-timestamp(data["retrieved_utc"])).total_seconds()>1800:st.warning("Snapshot older than 30 minutes.")
        st.caption(data["coverage"])
        if data.get("possibly_limited"): st.warning("Provider response or public HTML prefix may be incomplete.")
        # Filter against user's present time, not archive time.
        end=datetime.now(UTC)
        start=end.astimezone(IST).replace(hour=0,minute=0,second=0,microsecond=0) if window=="Today (IST)" else end-timedelta(days={"Past 24 hours":1,"Past 7 days":7,"Past 30 days":30}[window])
        events=select(data["events"],center,radius,start,end)
        st.metric("Matching provider reports",len(events))
        if not events:st.info("No matching records in available data. This is not evidence of no earthquake.")
        else:
            st.dataframe(events,use_container_width=True,hide_index=True)
            # Unknown depth must not be assigned a fabricated numerical depth.
            known=[r for r in events if r["depth_km"] is not None]
            unknown=[r for r in events if r["depth_km"] is None]
            plot_map(rows=known,cells=density(events,.25))
            if unknown:st.caption(f"{len(unknown)} report(s) with unknown depth appear in the table and density, but not depth-colored markers.")
        kml_button(events,provider.lower()+"_regional_events.kml",description=f"{provider} {state}; retrieved {data['retrieved_utc']}. One provider only; no independent cross-source counting.")
        st.markdown("[Source]("+data["url"]+")")
    panel()
def ksndmc():
    title("KSNDMC station data import")
    st.markdown("[KSNDMC geological monitoring](https://ksndmc.org/en/Activities/Geological) • [NCS data request](https://seismo.gov.in/datasupply)")
    st.info("No authenticated station connection supplied. Import only data you are authorized to use, with verified calibration and metadata. No private feed is polled.")
    for name,col in [("Reported events","event_id,time_utc,latitude,longitude,depth_km,magnitude,magnitude_type,place,source_url"),("Acceleration","time_s,acc_m_s2"),("Velocity","time_s,vel_m_s")]:
        st.download_button(name+" CSV template",col+"\n",name.lower().replace(" ","_")+".csv")
    try:
        txt=upload_text("Authorized event CSV")
        if txt:
            events=parse_manual_catalogue(txt)
            st.warning("User-imported report; source, event classification and calibration are not independently verified.")
            st.dataframe(events)
            if events:plot_map(rows=events)
            kml_button(events,"ksndmc_import.kml",description="User-imported catalogue, not a live KSNDMC feed.")
    except Exception as e:st.error(str(e))
def waveform():
    title("P-wave and S-wave explorer")
    demo_mode=st.radio("Data",["Synthetic demonstration","Calibrated imported acceleration CSV"])
    try:
        if demo_mode.startswith("Synthetic"):
            t,a=demo();p0,s0=7.,13.;st.warning("SIMULATION — constructed wave packets, not observed earthquake.")
        else:
            text=upload_text("Calibrated acceleration CSV (time_s,acc_m_s2)")
            if text is None:return
            t,a=series(text,"acc_m_s2");p0=float(t[0]+.25*(t[-1]-t[0]));s0=float(t[0]+.6*(t[-1]-t[0]))
            st.warning("IMPORTED — picks are user-selected; waveform origin/calibration unverified.")
        p=st.number_input("P pick (s)",min_value=float(t[0]),max_value=float(t[-1]),value=p0)
        s=st.number_input("S pick (s)",min_value=float(t[0]),max_value=float(t[-1]),value=s0)
        st.metric("S − P interval",f"{phase_interval(t,p,s):.3f} s")
        plot_series(t,[("Acceleration",a)],"m/s²",[("P",p),("S",s)])
        st.caption("Manual phase labels are illustrative, not an automated validated phase detector or hypocentre solution.")
        st.download_button("Export trace CSV",csv_bytes(t,a,"acc_m_s2"),"synthetic_trace.csv" if demo_mode.startswith("Synthetic") else "imported_trace.csv")
    except Exception as e:st.error(str(e))
def instrument():
    title("Seismometer instrument-response correction")
    st.markdown("[EarthScope data access](https://service.earthscope.org/fdsnws/) • [ObsPy](https://docs.obspy.org/)")
    st.caption("Use matching StationXML response and contiguous miniSEED. Select appropriate prefilter for instrument bandwidth; no continuous data polling.")
    mode=st.radio("Source",["Upload miniSEED and StationXML","One-shot EarthScope request"])
    with st.form("response"):
        output=st.selectbox("Output",["ACC","VEL","DISP"])
        filt=st.text_input("Four prefilter corners (Hz)","0.02,0.05,10,15")
        if mode.startswith("Upload"):
            mseed=st.file_uploader("miniSEED",type=["mseed","ms","miniseed"])
            inv=st.file_uploader("StationXML",type=["xml"])
        else:
            net=st.text_input("Network (exact)");sta=st.text_input("Station");loc=st.text_input("Location","--");cha=st.text_input("Channel")
            a=st.text_input("Start UTC ISO + timezone");b=st.text_input("End UTC ISO + timezone (≤300 s)")
        submit=st.form_submit_button("Correct selected waveform")
    if submit:
        try:
            ff=tuple(map(float,filt.split(",")))
            if mode.startswith("Upload"):
                if mseed is None or inv is None:raise ValueError("Both files required")
                if max(mseed.size,inv.size)>10_000_000:raise ValueError("10 MB file limit")
                result=from_files(mseed.getvalue(),inv.getvalue(),output,ff)
            else:result=from_earthscope(net,sta,loc,cha,a,b,output,ff)
            st.session_state["seismic_corrected"]=(*result,output,mode)
        except Exception as e:
            st.session_state.pop("seismic_corrected",None)
            st.error(type(e).__name__+": "+str(e))
    if "seismic_corrected" in st.session_state:
        t,x,trace,start,output,source=st.session_state["seismic_corrected"]
        col={"ACC":"acc_m_s2","VEL":"vel_m_s","DISP":"disp_m"}[output]
        st.caption(f"{source} | {trace} | {start} | response-corrected; validate instrument metadata and processing before scientific use.")
        plot_series(t,[("Corrected",x)],col)
        st.download_button("Export corrected SI trace",csv_bytes(t,x,col),"corrected_"+col+".csv")
def peak_page(kind):
    title("Peak ground "+("acceleration (PGA)" if kind=="PGA" else "velocity (PGV)"))
    modes=["Synthetic demo","Imported calibrated "+("acceleration" if kind=="PGA" else "velocity")]
    if kind=="PGV":modes+=["Experimental derived velocity from acceleration"]
    mode=st.radio("Input",modes)
    try:
        if mode=="Synthetic demo":
            t,a=demo();x=a if kind=="PGA" else derive_velocity(t,a)
            st.warning("SIMULATION ONLY — not a Karnataka observation.")
        else:
            derived=mode.startswith("Experimental")
            col="acc_m_s2" if kind=="PGA" or derived else "vel_m_s"
            txt=upload_text("Calibrated CSV: time_s,"+col)
            if txt is None:return
            t,x=series(txt,col)
            st.warning("IMPORTED — calibration and provenance must be independently verified.")
            if derived:
                hp=st.number_input("Post-integration highpass Hz",min_value=.001,value=.1,format="%.3f")
                x=derive_velocity(t,x,hp);st.caption("Experimental derived result: linear detrend, trapezoidal integration, zero-phase Butterworth highpass; depends on processing.")
        stats=pga(t,x) if kind=="PGA" else pgv(t,x)
        st.json(stats)
        plot_series(t,[(kind,x)],"m/s²" if kind=="PGA" else "m/s")
        st.caption("Single component only; not MMI, earthquake magnitude, site safety, or a three-component peak.")
    except Exception as e:st.error(str(e))
def gnss_page():
    title("GNSS crustal displacement")
    st.markdown("[EarthScope GNSS data explorer](https://observablehq.com/@earthscope/gnss-data-access)")
    st.caption("One station, consistently processed reference frame and units. Import ENU offsets in mm with explicit UTC times; linear fit is descriptive, not tectonic proof.")
    mode=st.radio("Data",["Imported GNSS offsets","Synthetic demonstration"])
    try:
        if mode.startswith("Imported"):
            source=st.text_input("Station ID, processing solution, reference frame and source")
            txt=upload_text("time_utc,east_mm,north_mm,up_mm")
            if not txt:return
            if not source.strip():raise ValueError("Document station and reference frame first")
            st.warning("User-imported; data provenance unverified.")
        else:
            txt=(DATA/"fixtures/gnss_synthetic.csv").read_text();st.warning("SIMULATED GNSS — no observed crustal movement.")
        d=gnss(txt);fig=go.Figure()
        for i,c in enumerate(["East","North","Up"]):
            fig.add_trace(go.Scatter(x=d["time_utc"],y=d["positions"][:,i],mode="lines+markers",name=c))
        fig.update_layout(yaxis_title="Offset (mm)")
        st.plotly_chart(fig,use_container_width=True)
        st.dataframe([dict(component=c,net_mm=float(d["delta_mm"][i]),fit_mm_per_year=float(d["trend_mm_year"][i])) for i,c in enumerate(["East","North","Up"])])
        st.caption("Unweighted linear fit; no uncertainty, seasonal, coseismic or equipment-step model. Short windows are not reliable plate-velocity estimates.")
    except Exception as e:st.error(str(e))
def fault_page():
    title("Regional geological fault overlay")
    st.markdown("[GSI BhuKosh](https://bhukosh.gsi.gov.in/Bhukosh/Public) • [GEM Active Faults](https://www.globalquakemodel.org/product/active-faults-database)")
    st.info("No new authoritative Karnataka fault database is bundled. Import a verified and licensed WGS84 GeoJSON LineString/MultiLineString.")
    try:
        source=st.text_input("Dataset name, publisher, version, source URL and licence")
        txt=upload_text("Fault GeoJSON",("geojson","json"))
        if txt is None:return
        if not source.strip():raise ValueError("Dataset provenance is required")
        lines=line_features(json.loads(txt))
        if not lines:raise ValueError("No line geometry")
        st.warning("User-imported geometry; no verified attribution of an event to a fault.")
        plot_map(lines=lines)
        st.download_button("Download fault KML",make_kml(lines=lines,description="User-supplied geological geometry: "+source),"regional_faults.kml")
    except Exception as e:st.error(str(e))
@st.cache_data(ttl=900,show_spinner=False)
def history_query(provider,start,end):return query_fdsn(provider,start,end)
def historical():
    title("Historical seismic reports")
    st.caption("One provider at a time; 366-day maximum query and 2000-row limit. Counts are source reports; may include unspecified event types.")
    provider=st.selectbox("Catalogue",list(FDSN))
    today=datetime.now(UTC).date()
    with st.form("history"):
        a=st.date_input("Start date (UTC)",today-timedelta(days=30));b=st.date_input("End date (UTC, inclusive)",today)
        submit=st.form_submit_button("Query catalogue")
    if submit:
        try:
            data=history_query(provider,datetime.combine(a,datetime.min.time(),UTC),datetime.combine(b+timedelta(days=1),datetime.min.time(),UTC))
            st.session_state["seismic_history"]=data
        except Exception as e:st.session_state.pop("seismic_history",None);st.error(str(e))
    data=st.session_state.get("seismic_history")
    if data:
        st.write(data["provider"]+" | "+data["start_utc"]+" to "+data["end_utc"])
        if data["possibly_limited"]:st.warning("Possibly truncated by query cap; not complete.")
        events=data["events"];groups={}
        for e in events:
            m=e["time_utc"][:7];groups[m]=groups.get(m,0)+1
        fig=go.Figure(go.Bar(x=sorted(groups),y=[groups[k] for k in sorted(groups)]));fig.update_layout(yaxis_title="Provider reports")
        st.plotly_chart(fig,use_container_width=True);st.dataframe(events)
        kml_button(events,"historical_reports.kml",description="Historical single-source query; not a forecast.")
@st.cache_data(ttl=3600,show_spinner=False)
def stations_cached():return station_query()
def stations_page():
    title("Karnataka seismic station dashboard")
    st.markdown("[KSNDMC station monitoring](https://ksndmc.org/en/Activities/Geological)")
    st.write("Reported KSNDMC network sites include Hemavathi (Hassan), Harangi (Kodagu), KRS (Mysuru–Mandya), Supa (Uttara Kannada) and Linganamakki (Shivamogga). Station access and current health are not established.")
    st.caption("EarthScope registry metadata is a separate source; archived/ended station records aren't necessarily operational. The station list below is not the KSNDMC inventory.")
    if st.button("Discover EarthScope regional station metadata"):
        try:st.session_state["seis_stations"]=stations_cached()
        except Exception as e:st.session_state.pop("seis_stations",None);st.error(str(e))
    if "seis_stations" in st.session_state:
        rows=st.session_state["seis_stations"]
        st.dataframe(rows)
        actual=[r for r in rows if r["data_kind"]!="synthetic station"]
        if actual:
            fig=go.Figure(go.Scatter(x=[r["lon"] for r in actual],y=[r["lat"] for r in actual],mode="markers+text",text=[r["network"]+"."+r["station"] for r in actual],textposition="top center"))
            fig.update_layout(xaxis_title="Longitude",yaxis_title="Latitude")
            st.plotly_chart(fig,use_container_width=True)
        from .exports import station_kml
        st.download_button("Download station metadata KML",station_kml(actual),"earthscope_stations.kml")
        if not rows:st.info("No station metadata returned.")

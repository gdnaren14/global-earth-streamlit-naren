"""CPU-rendered visualizations with explicit provenance and user-driven requests."""
from datetime import datetime, timezone
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from .sources import DATA, archive, stations, query_params,request_wave,request_xml,stationxml,event_query
from .waveforms import geocsv,miniseed,assemble_segments,quality,noise_psd,synthetic
from .catalogue import bundled,candidate_groups,clusters,normalize
from .exports import kml_points
from .cartography import draw_coastlines
from live_engine.seismic_v10a.core import TOWNS,distance
from live_engine.seismic_v10a.providers import bundled_plates
SNAP=DATA/"snapshots"
REFERENCE="Historical EarthScope IU.ANMO.00.BHZ (New Mexico, USA; 2025-01-01 UTC), not Karnataka."
WARN="Research display; not an earthquake prediction, safety assessment, or warning system."
def show_df(rows):
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
def metadata(meta):
    with st.expander("Data provenance"):
        st.json(meta)
def fail(e):
    st.error(f"{type(e).__name__}: {e}")
def frame(fig):
    st.pyplot(fig);plt.close(fig)

def map_points(rows,scope="regional",station=False,colour=None):
    fig,ax=plt.subplots(figsize=(9,5.2),layout="constrained")
    draw_coastlines(ax)
    if scope=="regional":
        for _,coords in bundled_plates():
            xy=np.asarray(coords);ax.plot(xy[:,0],xy[:,1],color="#899ba5",lw=.6,alpha=.6)
        for town,(y,x) in TOWNS.items():
            ax.scatter(x,y,c="#146959",marker="^",s=36,zorder=5)
        ax.annotate("Chikkamagaluru / Hassan / Sakleshpur",(75.85,13.12),xytext=(76.5,13.85),fontsize=7,arrowprops=dict(arrowstyle="-",color="#146959"),color="#146959")
        ax.set(xlim=(72,81),ylim=(8,19))
    else:ax.set(xlim=(-180,180),ylim=(-90,90))
    valid=[e for e in rows if not station or e["kind"]=="provider metadata"]
    if valid:
        xs=[e["lon"] for e in valid];ys=[e["lat"] for e in valid]
        if colour:
            q=[e.get(colour) for e in valid];mask=[x is not None for x in q]
            if any(mask):
                vals=np.asarray([float(x) if x is not None else np.nan for x in q]);pts=ax.scatter(xs,ys,c=vals,cmap="viridis",s=24)
                fig.colorbar(pts,ax=ax,label={"depth_km":"Reported depth (km)","cluster":"Cluster ID"}.get(colour,colour))
            else:ax.scatter(xs,ys,s=20,color="#64748b")
        else:ax.scatter(xs,ys,s=25,marker="v" if station else "o",c="#dc7730",alpha=.85)
    ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",title="Provider metadata locations" if station else "Reported epicentres")
    ax.grid(alpha=.22);return fig

def station_page():
    st.title("FDSN station explorer")
    st.caption("IU global network subset or a South India bounding box. Metadata epochs do not establish live station telemetry.")
    scope=st.radio("Station coverage",["regional","global"],horizontal=True)
    use_live=st.button("Query EarthScope station metadata")
    key="seismic_d_station_"+scope
    if use_live:
        try:
            rows,meta=stations(scope);st.session_state[key]={"stations":rows,"meta":meta}
        except Exception as e:fail(e)
    d=st.session_state.get(key,archive("stations_"+scope))
    metadata(d["meta"])
    rows=d["stations"];real=[r for r in rows if r["kind"]=="provider metadata"]
    st.metric("Provider metadata rows (excluding synthetic-labelled)",len(real))
    if rows:
        show_df(rows);frame(map_points(real,scope,station=True))
        st.download_button("Download station layer KML",kml_points(rows,"EarthScope station metadata — not telemetry",True),"station_metadata.kml")
    else:st.info("No returned station rows. This does not establish that stations are absent.")

def selection():
    c=st.columns(4)
    net=c[0].text_input("Network","IU");sta=c[1].text_input("Station","ANMO")
    loc=c[2].text_input("Location","00");ch=c[3].text_input("Channel","BHZ")
    a=st.text_input("Start UTC (ISO 8601)","2025-01-01T00:00:00Z")
    b=st.text_input("End UTC (max 10 minutes)","2025-01-01T00:02:00Z")
    return net,sta,loc,ch,a,b
def plot_wave(w):
    q=quality(w);fig,ax=plt.subplots(figsize=(10,3),layout="constrained")
    # Plot actual samples, never draw lines through gaps or overlaps.
    t=w["t"];x=w["x"]; delta=np.diff(t)*w["rate"];split=np.flatnonzero(np.abs(delta-1)>.003)+1
    for i,seg in enumerate(np.split(np.arange(len(x)),split)):
        ax.plot(t[seg]-t[0],x[seg],lw=.8,color="#2865a1",marker="." if len(seg)==1 else None)
    ax.set(xlabel="Seconds from first returned sample",ylabel="Digital counts",title=w["sid"]);ax.grid(alpha=.2)
    frame(fig);return q

def waveform_page():
    st.title("Seismic waveform acquisition")
    st.caption("On-demand, bounded historical/recent window. No continuous polling; a successful HTTP response verifies only the requested time window.")
    p=selection()
    if st.button("Request waveform (GeoCSV)"):
        try:
            params=query_params(*p);raw,meta=request_wave(params)
            st.session_state["seismic_d_wave_meta"]=meta
            st.session_state["seismic_d_wave_raw"]=raw
        except Exception as e:fail(e)
    raw=st.session_state.get("seismic_d_wave_raw",(SNAP/"anmo_historical.csv").read_bytes())
    meta=st.session_state.get("seismic_d_wave_meta",archive("waveform_reference")["geocsv"])
    if "seismic_d_wave_raw" not in st.session_state:st.info(REFERENCE)
    metadata(meta)
    if not raw:st.info("No returned data for the requested interval.");return
    try:
        w=geocsv(raw);q=plot_wave(w);show_df([q])
        st.download_button("Download waveform GeoCSV",raw,"waveform.csv","text/csv")
    except Exception as e:fail(e)

def miniseed_page():
    st.title("MiniSEED waveform importer")
    st.caption("Raw recorded digital counts, not calibrated acceleration. Imported segments remain separate.")
    u=st.file_uploader("Upload MiniSEED",type=["mseed","miniseed","seed"])
    raw=u.getvalue() if u else (SNAP/"anmo_historical.mseed").read_bytes()
    if not u:st.info(REFERENCE);metadata(archive("waveform_reference")["miniseed"])
    try:
        seg=miniseed(raw)
        ids=sorted(set(s["sid"] for s in seg))
        sid=st.selectbox("Channel",ids)
        chosen=[s for s in seg if s["sid"]==sid]
        idx=st.selectbox("Segment",range(len(chosen)))
        q=plot_wave(chosen[idx]);show_df([q]);st.metric("Segments for selected channel",len(chosen))
    except Exception as e:fail(e)

def stationxml_page():
    st.title("StationXML instrument metadata")
    st.caption("Instrument response stages and channel epoch metadata. No automatic response correction on this page.")
    u=st.file_uploader("Upload StationXML",type=["xml"])
    p=selection()
    if st.button("Query FDSN response metadata"):
        try:
            raw,meta=request_xml(query_params(*p));st.session_state["seismic_d_xml"]=raw;st.session_state["seismic_d_xml_meta"]=meta
        except Exception as e:fail(e)
    if u:raw=u.getvalue();st.info("User-uploaded metadata; provenance not independently verified.")
    else:
        raw=st.session_state.get("seismic_d_xml",(SNAP/"anmo_station.xml").read_bytes())
        if "seismic_d_xml" not in st.session_state:st.info(REFERENCE)
        metadata(st.session_state.get("seismic_d_xml_meta",archive("waveform_reference")["stationxml"]))
    if not raw:st.info("No returned channels.");return
    try:
        rows=stationxml(raw);show_df(rows);st.download_button("Download StationXML",raw,"station.xml","application/xml")
    except Exception as e:fail(e)

def trace_input():
    mode=st.radio("Input",["Historical ANMO GeoCSV","Synthetic signal","Upload GeoCSV","Upload MiniSEED"])
    if mode=="Historical ANMO GeoCSV":
        st.info(REFERENCE);return geocsv((SNAP/"anmo_historical.csv").read_bytes())
    if mode=="Synthetic signal":st.info("Synthetic signal; not measured Karnataka data.");return synthetic()
    u=st.file_uploader("Waveform input",type=["csv"] if mode=="Upload GeoCSV" else ["mseed","miniseed","seed"])
    if not u:return None
    if mode=="Upload GeoCSV":return geocsv(u.getvalue())
    seg=miniseed(u.getvalue())
    sid=st.selectbox("Channel",sorted({x["sid"] for x in seg}))
    return assemble_segments([x for x in seg if x["sid"]==sid])

def noise_page():
    st.title("Seismic noise spectrum")
    st.caption("Welch PSD in digital counts²/Hz, not ground acceleration or Peterson noise model comparison.")
    try:
        w=trace_input()
        if w is None:return
        f,p=noise_psd(w,st.select_slider("FFT segment samples",[64,128,256,512,1024],value=256))
        fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
        mask=(f>0)&(p>0);ax.loglog(f[mask],p[mask],color="#266b96");ax.grid(alpha=.2)
        ax.set(xlabel="Frequency (Hz)",ylabel="Power spectral density (counts²/Hz)",title=w["sid"]);frame(fig)
        st.download_button("Download PSD CSV",pd.DataFrame({"frequency_hz":f,"psd_counts2_per_hz":p}).to_csv(index=False),"noise_psd.csv")
    except Exception as e:fail(e)

def connectivity_page():
    st.title("Station connectivity diagnostics")
    st.warning("Metadata availability and historical waveform delivery are not current real-time station uptime.")
    refs=archive("waveform_reference")
    combined=[]
    for scope in ["regional","global"]:
        d=archive("stations_"+scope)
        combined.append(dict(service="Station "+scope,http=d["meta"]["http_status"],retrieved=d["meta"]["retrieved_utc"],evidence=str(len(d["stations"]))+" metadata rows incl. synthetic-labelled"))
    for name in ["geocsv","miniseed","stationxml"]:
        d=refs[name];combined.append(dict(service=name,http=d["http_status"],retrieved=d["retrieved_utc"],evidence="Historical ANMO response"))
    show_df(combined)
    if st.button("Test regional station metadata endpoint"):
        try:
            rows,meta=stations("regional");metadata(meta);st.write(f"HTTP {meta['http_status']}; {len(rows)} returned metadata rows.")
        except Exception as e:fail(e)
    st.info("Continuous SeedLink, local KSNDMC telemetry and GNSS are not connected by this release.")

def quality_page():
    st.title("Waveform data quality")
    st.caption("Internal timing gaps, off-grid timestamps, repeated values and raw-count statistics; not calibrated instrument health.")
    try:
        w=trace_input()
        if w is None:return
        if w["kind"].startswith("synthetic") and st.checkbox("Demonstrate a missing interval"):
            keep=np.r_[0:500,520:len(w["x"])];w=dict(w,t=w["t"][keep],x=w["x"][keep])
        q=plot_wave(w);c=st.columns(3)
        c[0].metric("Missing internal samples",q["missing_between_samples"]);c[1].metric("Gap intervals",q["gap_intervals"]);c[2].metric("Duplicate/reverse intervals",q["duplicate_or_reverse_intervals"])
        show_df([q])
        if not q["timing_contiguous"]:st.warning("Timing discontinuities present; do not treat as a continuous calibrated recording.")
    except Exception as e:fail(e)

def events_input():
    records,meta=bundled()
    st.caption("Frozen source archive windows differ. USGS 2015–2025 regional box; NCS/EMSC/GFZ prior snapshots. Data coverage is incomplete.")
    meta=dict(meta,other_catalogues="V1.0C frozen provider-separated archives");metadata(meta)
    selected=st.selectbox("Provider",["USGS","NCS","EMSC","GFZ"])
    rows=[e for e in records if e["source"]==selected]
    if selected=="USGS" and st.checkbox("Use a fresh USGS query"):
        a=st.text_input("Start UTC","2025-01-01")
        b=st.text_input("End UTC",datetime.now(timezone.utc).date().isoformat())
        if st.button("Fetch regional USGS catalogue"):
            try:
                xs,m=event_query(a,b);st.session_state["seismic_d_usgs"]=(xs,m)
            except Exception as e:fail(e)
        if "seismic_d_usgs" in st.session_state:rows,m=st.session_state["seismic_d_usgs"];metadata(m)
        else:st.info("Showing archived USGS until a successful query.")
    return rows

def depth_page():
    st.title("Earthquake depth visualization")
    st.caption("Reported catalogue depths, not measured shaking at towns.")
    rows=events_input()
    x=[e for e in rows if e["depth_km"] is not None]
    st.metric("Records with reported depth",len(x));frame(map_points(x,colour="depth_km"))
    if x:
        fig,ax=plt.subplots(figsize=(8,3),layout="constrained")
        ax.hist([e["depth_km"] for e in x],bins=min(15,max(3,len(x))),color="#397da7");ax.set(xlabel="Reported depth (km)",ylabel="Source records");frame(fig);show_df(x)
        st.download_button("Download depth KML",kml_points(x,"Reported event depths — surface projection"),"depth.kml")

def dedup_page():
    st.title("Earthquake candidate deduplication")
    st.caption("One record per provider identity; candidate cross-provider groups use time, distance and depth bounds, with complete-link matching and no averaging. Not confirmed event identities.")
    rows,m=bundled();metadata(m)
    sec=st.slider("Time tolerance (seconds)",5,120,45);km=st.slider("Epicentral distance tolerance (km)",5,100,40)
    dep=st.slider("Depth difference tolerance (km)",0,100,40)
    groups=candidate_groups(rows,sec,km,dep)
    st.metric("Source records",len(groups));st.metric("Candidate groups (not event count)",len({x["candidate_group"] for x in groups}))
    show_df(groups);st.download_button("Download candidate grouping",pd.DataFrame(groups).to_csv(index=False),"candidate_groups.csv")

def cluster_page():
    st.title("Regional earthquake clustering")
    st.caption("Single-provider connected components in epicentral space and time. Links may chain; clusters are not aftershock classifications or forecasts.")
    rows=events_input()
    h=st.slider("Maximum pairwise link time (hours)",1,168,24);km=st.slider("Maximum link distance (km)",10,200,60)
    x=clusters(rows,h,km);st.metric("Descriptive clusters",len({e["cluster"] for e in x}))
    frame(map_points(x,colour="cluster"));show_df(x)
    st.download_button("Download descriptive clusters CSV",pd.DataFrame(x).to_csv(index=False),"clusters.csv")

def hypocentre_page():
    st.title("3D earthquake hypocentres")
    st.caption("CPU-rendered longitude/latitude/depth chart. Depth positive downward; not a geological cross-section or local fault model.")
    rows=events_input();rows=[e for e in rows if e["depth_km"] is not None]
    if rows:
        az=st.slider("Azimuth",0,360,225);el=st.slider("Elevation",5,80,25)
        fig=plt.figure(figsize=(9,5.5),layout="constrained");ax=fig.add_subplot(111,projection="3d")
        pts=ax.scatter([e["lon"] for e in rows],[e["lat"] for e in rows],[e["depth_km"] for e in rows],c=[e["depth_km"] for e in rows],cmap="viridis")
        ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",zlabel="Depth (km)");ax.invert_zaxis();ax.view_init(el,az)
        fig.colorbar(pts,ax=ax,shrink=.65,pad=.1,label="Reported depth (km)");frame(fig)
        st.download_button("Download surface projection KML",kml_points(rows,"Hypocentre records — depth in description"),"hypocentres.kml")
    else:st.info("No records with reported depth.")

def dashboard_page():
    st.title("Karnataka regional seismic dashboard")
    st.warning(WARN)
    rows,meta=bundled();metadata(meta)
    mode=st.radio("Catalogue window",["Frozen multi-provider archive","Latest scheduled USGS 30-day snapshot"])
    if mode.startswith("Latest"):
        d=archive("usgs_recent");rows=d["events"];metadata(d["meta"]);st.caption("USGS only. Snapshot time is shown in provenance.")
    town=st.selectbox("Town",list(TOWNS));km=st.slider("Radius (km)",25,500,200)
    near=[dict(e,distance_km=round(distance(TOWNS[town],(e["lat"],e["lon"])),2)) for e in rows if distance(TOWNS[town],(e["lat"],e["lon"]))<=km]
    summary=[dict(provider=s,records=sum(e["source"]==s for e in near)) for s in ["USGS","NCS","EMSC","GFZ"]];show_df(summary)
    st.caption("Different archive windows; do not sum these as unique earthquakes. Missing events do not indicate no seismic activity.")
    frame(map_points(near,colour="depth_km"))
    d=archive("stations_regional");st.subheader("Regional station metadata");show_df(d["stations"]);metadata(d["meta"])
    st.info("Regional station metadata only. Live Karnataka waveform data are not verified.")
    show_df(near);st.download_button("Download reported events KML",kml_points(near,"Regional source records, not deduplicated"),"regional_events.kml")

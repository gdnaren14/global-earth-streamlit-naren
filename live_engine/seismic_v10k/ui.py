"""Public catalogue plus isolated authorized waveform/metadata review."""
import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from .catalogue import ROOT,FIXTURES,LATEST,archive,read_latest,freshness,age_hours,fetch,sha
from .waveforms import parse_mseed,parse_stationxml,trace_rows,channel_rows,metadata_match,MAX_MSEED,MAX_XML
from .exports import archive_kml,latest_kml
from live_engine.seismic_v10j.evidence import bundled_reports,read_uploaded_reports,report_rows,AUTHORITY_LINKS

HIST=ROOT/"data/seismic_v10d/snapshots"
def heading(title):
    st.title(title)
    st.caption("SEISMIC-V1.0K · Regional observatory and official data integration")
    st.info("Research only. Catalogue coverage is incomplete. Data retrieval does not establish physical source, predict an earthquake or constitute an alert.")

def sources():
    for title,url in AUTHORITY_LINKS: st.markdown(f"[{title}]({url})")

def snapshot():
    try:return read_latest()
    except (ValueError,OSError,KeyError,TypeError) as exc:
        st.warning("Published snapshot invalid or unavailable; no claim of current data.")
        return None
def display_latest(s):
    st.write(freshness(s))
    if s is None:
        st.info("No validated V1.0K snapshot is available yet. Run the GitHub workflow or query manually on page 274.")
        return
    st.write("Retrieved UTC:",s["retrieved_utc"])
    st.write("Provider generated UTC:",s["provider_generated_utc"] or "Not supplied")
    st.write("Query window:",s["params"]["starttime"],"—",s["params"]["endtime"])
    st.write("HTTP status:",s["http_status"])
    st.write("Provider body SHA-256:",s["raw_sha256"])
    st.metric("Reported earthquakes in query",len(s["events"]))
    if s["truncated_or_at_limit"]:st.warning("Response at query cap; potentially incomplete.")
    if not s["events"]:st.warning("No records returned for this query; this does not establish absence of shaking or earthquakes.")
    else: st.dataframe(pd.DataFrame(s["events"]),hide_index=True)
    st.download_button("Download public query KML",latest_kml(s),"usgs_regional_query.kml","application/vnd.google-earth.kml+xml")
def observatory_page():
    heading("Regional seismic observatory")
    r=bundled_reports()[0]
    st.subheader("Dakshina Kannada case (user-supplied)")
    a,b,c=st.columns(3);a.metric("Reported magnitude",r["magnitude"]);b.metric("Depth (reported)",f'{r["depth_km"]} km');c.metric("Supplied status",r["review_status"])
    st.write("Origin UTC:",r["origin_utc"])
    st.warning("No actual waveform or independently retrieved NCS/KSNDMC bulletin for the supplied event.")
    st.subheader("Published USGS catalogue")
    display_latest(snapshot());sources()
def bulletin_page():
    heading("Official bulletin intake")
    st.write("Open the official portal and transcribe the bulletin or upload the JSON template. A named authority is not independent authentication.")
    sources()
    template=ROOT/"data/seismic_v10j/fixtures/report_template.json"
    st.download_button("Download V1.0J report template",template.read_bytes(),"report_template.json","application/json")
    st.dataframe(pd.DataFrame(report_rows(bundled_reports())),hide_index=True)
    if st.checkbox("I have permission to process this bulletin"):
        f=st.file_uploader("Authorized bulletin transcription JSON",type=["json"])
        if f:
            if f.size>256000:st.warning("File exceeds cap");return
            try:
                rows=read_uploaded_reports(f.getvalue());st.caption("Upload SHA-256: "+sha(f.getvalue()))
                st.dataframe(pd.DataFrame(report_rows(rows)),hide_index=True)
                st.warning("Operator-supplied records only. No equivalence to the user case inferred.")
            except ValueError as e:st.warning(str(e))
@st.cache_data(ttl=3600,show_spinner=False)
def fetch_cached():
    return fetch()
def catalogue_page():
    heading("USGS regional catalogue")
    st.caption("Fixed region: 8–19° N, 72–81° E (includes Karnataka and adjacent areas). Last 30 days, reported earthquake records, magnitude ≥0, limit 2000. Catalogue completeness varies.")
    st.write("For periodic publication, run the workflow in GitHub. Optional on-demand retrieval is cached for one hour.")
    if st.button("Query USGS now (on-demand)"):
        try:
            st.session_state["k_live_result"]=fetch_cached()
            st.session_state["k_live_error"]=False
        except Exception:
            st.session_state["k_live_error"]=True
            st.session_state.pop("k_live_result",None)
    if st.session_state.get("k_live_error"):
        st.warning("USGS query failed or response was invalid; showing last published snapshot only.")
    s=st.session_state.get("k_live_result")
    if s:st.caption("On-demand session result, not published.")
    display_latest(s if s else snapshot())
def authorized_inputs(need_mseed=True,need_xml=True):
    mode=st.radio("Data source",["Bundled historical ANMO example","Authorized upload (private app only)"])
    if mode=="Bundled historical ANMO example":
        st.warning("Historical provider observation from ANMO, 1 January 2025, outside Karnataka; unrelated to the December event.")
        return ((HIST/"anmo_historical.mseed").read_bytes() if need_mseed else None,
               (HIST/"anmo_station.xml").read_bytes() if need_xml else None)
    st.warning("Do not upload private data to a public deployment. New module processes files in memory; no repository or public KML publication of uploads.")
    if not st.checkbox("I have authority to process these data"):return None
    m=st.file_uploader("MiniSEED 2 (max 2 MB, uncompressed file)",type=["mseed","msd","seed"]) if need_mseed else None
    x=st.file_uploader("FDSN StationXML (max 2 MB)",type=["xml"]) if need_xml else None
    if (need_mseed and m is None) or (need_xml and x is None):return None
    if (m is not None and m.size>MAX_MSEED) or (x is not None and x.size>MAX_XML):st.warning("Upload exceeds cap");return None
    return (m.getvalue() if m else None,x.getvalue() if x else None)
def miniseed_page():
    heading("Authorized MiniSEED waveform viewer")
    inputs=authorized_inputs(need_xml=False)
    if inputs is None:return
    try:s=parse_mseed(inputs[0])
    except ValueError as e:st.warning(str(e));return
    st.caption("MiniSEED SHA-256: "+sha(inputs[0]))
    st.dataframe(pd.DataFrame(trace_rows(s)),hide_index=True)
    pick=st.selectbox("Trace segment",list(range(len(s))),format_func=lambda i:s[i].id+" · "+str(s[i].stats.starttime))
    tr=s[pick]
    t=np.arange(len(tr.data))/tr.stats.sampling_rate
    fig,ax=plt.subplots(figsize=(10,3),layout="constrained")
    # Display at most 5000 samples in a selected interval. No interpolation.
    lo,hi=0,min(5000,len(t))
    if len(t)>5000:
        lo=st.slider("First displayed sample",0,len(t)-5000,0)
        hi=lo+5000
    ax.plot(t[lo:hi],tr.data[lo:hi],lw=.7,color="#12758c")
    ax.set(xlabel="Seconds since segment start",ylabel="Raw sample values (units unconfirmed)",title="Recorded segment")
    st.pyplot(fig);plt.close(fig)
    st.caption("No response removal, trigger classification, origin association or magnitude recalculation.")
def stationxml_page():
    heading("StationXML metadata review")
    inputs=authorized_inputs(need_mseed=False)
    if inputs is None:return
    try:i=parse_stationxml(inputs[1])
    except ValueError as e:st.warning(str(e));return
    st.caption("StationXML SHA-256: "+sha(inputs[1]))
    st.dataframe(pd.DataFrame(channel_rows(i)),hide_index=True)
    st.write("Declared response and epoch metadata are not proof of data calibration.")
def match_page():
    heading("Waveform and metadata consistency")
    inputs=authorized_inputs()
    if inputs is None:return
    try:s=parse_mseed(inputs[0]);i=parse_stationxml(inputs[1])
    except ValueError as e:st.warning(str(e));return
    st.dataframe(pd.DataFrame(metadata_match(s,i)),hide_index=True)
    st.caption("Exact channel identifier, full trace epoch and declared rate check only; cannot authenticate data, establish event identity, or confirm instrument correction.")
def historical_page():
    heading("Regional historical earthquake timeline")
    meta,rows=archive()
    st.write("Bundled archive (2015–2025 query). Retrieved:",meta["retrieved_utc"])
    st.caption("Selected reported events, not a complete seismic record or recurrence model.")
    df=pd.DataFrame(rows)
    if len(df):
        y=pd.to_datetime(df["time_utc"],utc=True)
        start,end=int(y.dt.year.min()),int(y.dt.year.max())
        year=st.slider("Start year",start,end,start) if end>start else start
        df=df[y.dt.year>=year].copy()
        fig,ax=plt.subplots(figsize=(10,3),layout="constrained")
        ax.scatter(pd.to_datetime(df["time_utc"],utc=True),df["mag"],color="#12758c",s=48)
        ax.set(xlabel="Origin UTC",ylabel="Reported magnitude (mixed scales)");ax.grid(alpha=.2)
        st.pyplot(fig);plt.close(fig)
        st.dataframe(df,hide_index=True)
    st.download_button("Download full historical archive KML",archive_kml(),"usgs_regional_historical.kml","application/vnd.google-earth.kml+xml")
def region_map_page():
    heading("Regional catalogue and geological context")
    meta,rows=archive()
    s=snapshot();mode=st.radio("Catalogue layer",["Prior historical archive","Published recent USGS snapshot"])
    if mode.startswith("Published"):
        rows=s["events"] if s else []
        st.caption(freshness(s))
    else:st.caption("Historical source: "+meta["retrieved_utc"])
    geo=json.loads((ROOT/"data/seismic_v10d/assets/coastlines.geojson").read_text())
    fig,ax=plt.subplots(figsize=(7,6),layout="constrained")
    for f in geo["features"]:
        g=f["geometry"]
        for coords in ([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []):
            a=np.array(coords);ax.plot(a[:,0],a[:,1],color="#a5b1bd",lw=.8)
    if rows:ax.scatter([r["lon"] for r in rows],[r["lat"] for r in rows],s=38,c="#13788c",label="Catalogue record")
    r=bundled_reports()[0]
    ax.scatter([r["longitude"]],[r["latitude"]],marker="*",s=120,c="#c78636",label="User-supplied bulletin")
    ax.set(xlim=(72,81),ylim=(8,19),xlabel="Longitude °E",ylabel="Latitude °N",aspect="equal")
    ax.legend(loc="upper right",fontsize=8);ax.grid(alpha=.2)
    st.pyplot(fig);plt.close(fig)
    st.caption("Coastline inherited from Natural Earth low-resolution assets. Stars are separate reports, not matches; markers show reported locations only.")
    st.image(str(ROOT/"data/seismic/assets/tectonic_context.png"),caption="Inherited educational geological context; not event-specific fault attribution")
def refresh_page():
    heading("Automatic catalogue refresh status")
    st.write("Workflow: Refresh regional USGS earthquake catalogue (V1.0K). Scheduled at minute 17 every 6 hours UTC, subject to GitHub scheduling and write permissions.")
    st.code(".github/workflows/update_seismic_v10k.yml")
    st.markdown("[Open GitHub Actions](https://github.com/gdnaren14/global-earth-streamlit-naren/actions)")
    display_latest(snapshot())
    st.write("A failed fetch does not replace the last successful snapshot. Only public USGS data is written by the scheduled job.")
def console_page():
    heading("Integrated regional observatory dashboard")
    observatory_summary()
    st.subheader("Historical provider waveform and metadata example")
    s=parse_mseed((HIST/"anmo_historical.mseed").read_bytes());i=parse_stationxml((HIST/"anmo_station.xml").read_bytes())
    st.warning("Historical ANMO example only; outside Karnataka and unrelated to the event.")
    st.dataframe(pd.DataFrame(metadata_match(s,i)),hide_index=True)
    st.caption("For actual regional waveforms, obtain authorized MiniSEED and matching StationXML from the provider.")
    sources()
def observatory_summary():
    r=bundled_reports()[0];st.write("Case: user-supplied M4.0 Dakshina Kannada bulletin — source unverified.")
    st.write("Reported UTC:",r["origin_utc"])
    display_latest(snapshot())

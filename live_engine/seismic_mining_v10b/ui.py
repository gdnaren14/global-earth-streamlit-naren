"""SM016–SM025: private, session-only evidence integration."""
import json
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt
from .evidence import ROOT,FIXTURES,ARCHIVE,attach,entries,consistency,summary,historical_pair
from .response import match,corrected_velocity,trace_rows,channel_rows
from live_engine.seismic_mining.records import historical,bulletin
from live_engine.seismic_mining.graphics import timeline
MODULES=[
"Official seismic data request guide","Authorized evidence register","Authorized waveform intake review",
"StationXML response metadata review","Instrument response correction research","Official mining log review",
"Independent source mechanism reports","Historical seismic evidence comparison","Evidence consistency audit",
"Integrated regional evidence dashboard"]
def heading(n):
    st.title(f"SM{n:03d} · {MODULES[n-16]}")
    st.caption("Research-only evidence review • physical source not independently established")
def bundle():return st.session_state.get("sm_b_bundle")
def private_status():
    st.caption("Operator-provided files remain in Streamlit session memory; no file is published by this module.")
def show(fig):st.pyplot(fig);plt.close(fig)
def plotted(trace,unit,title):
    fig,ax=plt.subplots(figsize=(9,3.3));ax.plot(np.arange(trace.stats.npts)/trace.stats.sampling_rate,trace.data,lw=.8,color="#245c83")
    ax.set(title=title,xlabel="Seconds from trace start",ylabel=unit);ax.grid(alpha=.18);fig.tight_layout();show(fig)
def choose_pair(key):
    b=bundle();available=bool(entries(b,"waveform") and entries(b,"station_metadata"))
    options=["Historical ANMO archive (outside Karnataka)"]
    if available:options.append("Authorized registered waveform + StationXML")
    pick=st.radio("Evidence source",options,key=key)
    if pick==options[0]:return *historical_pair(),True
    return entries(b,"waveform")[0][1],entries(b,"station_metadata")[0][1],False
def sm016():
    heading(16)
    st.markdown("[NCS data portal](https://seismo.gov.in/data-portal/) · [NCS waveform data request](https://seismo.gov.in/datasupply) · [KSNDMC geological monitoring](https://ksndmc.org/en/Activities/Geological) · [Karnataka Mines and Geology](https://dmg.karnataka.gov.in/)")
    st.write("Request the authority bulletin, event identifier, original waveform, matching StationXML, instrument response, uncertainty and independent source report. Request authorized industrial records separately; these are not publicly bundled.")
    st.warning("NCS published waveform request service describes events M5.5 and above. Contact NCS or KSNDMC for availability of a specific smaller event. No request has been submitted by this app.")
    st.download_button("Download request checklist",(FIXTURES/"data_request_checklist.txt").read_bytes(),"data_request_checklist.txt")
def sm017():
    heading(17);st.warning("Use an access-controlled private deployment and only documents you are authorized to process. Do not upload private evidence to GitHub. Declared hashes and issuers do not authenticate a source.")
    st.download_button("Download manifest schema example",(FIXTURES/"manifest_template.json").read_bytes(),"manifest_template.json")
    st.download_button("Download source report schema example",(FIXTURES/"source_report_template.json").read_bytes(),"source_report_template.json")
    st.download_button("Download mining activity CSV header",(ROOT/"data/seismic_mining/fixtures/mining_activity_template.csv").read_bytes(),"mining_activity_template.csv")
    approved=st.checkbox("I have authorization to process these files")
    if approved:
        m=st.file_uploader("Evidence manifest JSON",type=["json"],key="sm_b_m")
        files=st.file_uploader("Exact files declared by manifest",type=["mseed","msd","xml","csv","json"],accept_multiple_files=True,key="sm_b_f")
        if st.button("Validate and register",disabled=not (m and files)):
            try:
                if len(files)>8 or len({x.name for x in files})!=len(files):raise ValueError("At most 8 unique filenames")
                st.session_state["sm_b_bundle"]=attach(m.getvalue(),{x.name:x.getvalue() for x in files})
                st.success("Registered after integrity and parse checks; not authenticated.")
            except ValueError as e:st.error(str(e))
    if st.button("Clear all V1.0B session evidence"):
        st.session_state.pop("sm_b_bundle",None)
        # uploader state will remain in current browser until manually removed.
    p=bundle()
    st.metric("Registered evidence files",summary(p)["registered_files"])
    if p:st.dataframe(consistency(p));st.caption("Manifest SHA-256: "+p["manifest_sha256"])
    private_status()
def sm018():
    heading(18);b=entries(bundle(),"waveform")
    if b:
        s=b[0][1];st.caption("Authorized operator-supplied MiniSEED 2. Association not established.")
    else:
        s,_=historical_pair();st.info("Historical ANMO example from 1 Jan 2025, not the regional event. Register local files via SM017.")
    st.dataframe(trace_rows(s))
    i=st.selectbox("Trace segment",range(len(s)),format_func=lambda i:s[i].id)
    plotted(s[i],"Raw sample value (unverified units)","Waveform trace")
def sm019():
    heading(19);s,i,archive=choose_pair("sm_b_match")
    if archive:st.info("Testing historical ANMO response metadata only.")
    st.dataframe(channel_rows(i));st.dataframe(match(s,i))
    st.caption("Full epoch/ID/rate consistency and response presence do not establish calibration or association.")
def sm020():
    heading(20);s,i,archive=choose_pair("sm_b_correct")
    t=s[st.selectbox("Trace",range(len(s)),format_func=lambda j:s[j].id)]
    if archive:st.info("Historical ANMO demonstration only, not regional event evidence.")
    st.warning("Review filter choice, input counts, timing, complete response and noise before interpreting. Output is nominal band-limited velocity, not a calibrated ground-motion result.")
    fs=float(t.stats.sampling_rate);n=t.stats.npts
    # Defaults are example fractions of Nyquist, and depend on trace duration.
    vals=(.0015*fs/2,.0025*fs/2,.35*fs/2,.45*fs/2)
    cols=st.columns(4);corners=[cols[j].number_input(f"f{j+1} (Hz)",value=float(vals[j]),format="%.6f") for j in range(4)]
    if st.button("Compute nominal response-corrected velocity"):
        try:
            v,meta=corrected_velocity(t,i,corners)
            st.json(meta);fig,(a,b)=plt.subplots(2,1,figsize=(9,5.2),sharex=True)
            x=np.arange(n)/fs;a.plot(x,t.data,c="#245d83",lw=.7);a.set(ylabel="Raw values",title="Input trace")
            b.plot(x,v.data,c="#22877d",lw=.7);b.set(ylabel="Nominal m/s",xlabel="Seconds from trace start",title="Response-corrected estimate")
            fig.tight_layout();show(fig)
        except ValueError as e:st.error(str(e))
def sm021():
    heading(21);x=entries(bundle(),"mining_activity")
    if not x:st.info("No authorized mining activity logs registered. Import via SM017. Missing records do not establish absence.");return
    r,rows=x[0];st.caption("Declared record reference: "+r["record_reference"]+" • Not authenticated")
    st.metric("Intake records",len(rows));st.dataframe(rows)
    st.warning("Records do not prove that a seismic event was caused by an operation.")
def sm022():
    heading(22);r=entries(bundle(),"source_report")
    if not r:st.info("No independent source-mechanism report supplied. Obtain original authority or expert documentation.");return
    st.dataframe([x for _,x in r]);st.json(summary(bundle()))
    st.warning("Reported source labels are transcribed claims, not classifications by this software. Different claims may require reconciliation by specialists.")
def sm023():
    heading(23);meta,rows=historical()
    st.metric("Historical reported earthquakes",len(rows));show(timeline(rows));st.dataframe(rows)
    st.caption("USGS selected regional archive, 2015–2025. Not comprehensive, not a mining inventory or event matching. Magnitude types may differ.")
    with st.expander("Archive provenance"):st.json(meta)
def sm024():
    heading(24);p=bundle()
    st.json(summary(p))
    if p:st.dataframe(consistency(p))
    st.caption("Identical claimed event references and hashes demonstrate consistency, not official authentication.")
    st.download_button("Download redacted consistency summary",json.dumps(summary(p),indent=2),"evidence_audit_summary.json")
def sm025():
    heading(25);p=bundle();s=summary(p)
    a,b,c=st.columns(3);a.metric("Registered files",s["registered_files"]);b.metric("Source reports",s["source_statement_count"]);c.metric("Declared reference mismatches",s["declared_event_reference_mismatches"])
    st.warning("Physical source: not independently established")
    st.json(s["document_counts"])
    if p:st.dataframe(consistency(p))
    st.write("Use the evidence register, reviewed station metadata and independent expert report before any conclusion. No conclusion is generated by these modules.")
    st.download_button("Download static Google Earth evidence overview",(ROOT/"google_earth/seismic_mining_v10b/regional_evidence_overview.kmz").read_bytes(),"regional_evidence_overview.kmz")
    st.download_button("Download redacted review JSON",json.dumps(s,indent=2),"regional_evidence_summary.json")

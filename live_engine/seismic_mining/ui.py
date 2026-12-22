"""Fifteen evidence review pages, independent source classes and session-only intake."""
import json
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt
from .records import ROOT,FIXTURES,bulletin,mining_records,site_points,historical,correlations,depth_interval,sha
from .signals import archived_trace,import_traces,demo_trace,phase_windows,station_comparison
from .review import CHECKS,STATES,assessment,evidence_status
from .graphics import waveform,fft,spectro,tensor,map_points,timeline
from .exports import user_sites_kml,MODULES

def heading(no):
    ident,name=MODULES[no-1];st.title(f"{ident} · {name}")
    st.caption("Research evidence review • no automatic source attribution or earthquake warning")
def show(fig):st.pyplot(fig);plt.close(fig)
def reports():return st.session_state.get("sm_reports",bulletin())
def event(key):
    r=reports();i=st.selectbox("Reported bulletin",range(len(r)),format_func=lambda i:f"{r[i]['report_id']} — {r[i]['region']}",key=key)
    return r[i]
def sites():return st.session_state.get("sm_sites",[])
def traces():return st.session_state.get("sm_traces",[])
def signal(key):
    modes=["Historical ANMO archive","Synthetic two-tone mathematical signal"]
    if traces():modes.append("Authorized uploaded recordings")
    mode=st.selectbox("Trace source",modes,key=key+"mode")
    if mode==modes[0]:return archived_trace()
    if mode==modes[1]:return demo_trace()
    ts=traces();i=st.selectbox("Trace",range(len(ts)),format_func=lambda i:ts[i]["id"],key=key+"trace")
    return ts[i]
def details(t):st.caption(f"{t['provenance']} • {t['fs']:g} Hz • {len(t['values'])} samples • {t['unit']}")
def intake(label,types,key):
    st.warning("Use only authorized files on an access-controlled deployment. Uploaded data remain in this session, not committed or published by this app.")
    approved=st.checkbox("I am authorized to process these files",key=key+"approved")
    return st.file_uploader(label,type=types,disabled=not approved,key=key+"file") if approved else None
def sm001():
    heading(1);st.markdown("[NCS official portal](https://seismo.gov.in/) · [KSNDMC geological monitoring](https://ksndmc.org/en/Activities/Geological)")
    st.info("Bundled user/media reports are claims, not primary-source authentication. Use the official bulletin to populate the supplied template.")
    st.download_button("JSON template",(ROOT/"data/seismic_v10j/fixtures/report_template.json").read_bytes(),"report_template.json")
    f=intake("Authorized bulletin JSON",["json"],"sm1")
    if f and st.button("Load bulletin"):
        try:st.session_state["sm_reports"]=bulletin(f.getvalue());st.session_state["sm_bulletin_hash"]=sha(f.getvalue())
        except ValueError as e:st.error(str(e))
    if st.button("Restore bundled reports"):st.session_state.pop("sm_reports",None);st.session_state.pop("sm_bulletin_hash",None)
    st.dataframe(reports());st.caption("Local SHA-256 (if uploaded): "+st.session_state.get("sm_bulletin_hash","No uploaded bulletin"))
def sm002():
    heading(2);st.info("No mining records are bundled. Import an authorized interval record, not a guessed location or assumed blast.")
    st.download_button("CSV header template",(FIXTURES/"mining_activity_template.csv").read_bytes(),"mining_activity_template.csv")
    f=intake("Authorized activity records CSV",["csv"],"sm2")
    if f and st.button("Load activity records"):
        try:st.session_state["sm_sites"]=mining_records(f.getvalue());st.session_state["sm_mining_hash"]=sha(f.getvalue())
        except ValueError as e:st.error(str(e))
    if st.button("Clear activity records"):st.session_state.pop("sm_sites",None);st.session_state.pop("sm_mining_hash",None)
    st.metric("Session activity records",len(sites()))
    if sites():st.dataframe(sites())
def sm003():
    heading(3);r=event("sm3event");p=site_points(sites())
    if not p:st.info("No authorized quarry/activity locations imported. Only the reported event is shown.")
    show(map_points(r,p))
    if p and st.checkbox("I authorize a local KML download of these coordinates (keep private)",key="sm3export"):
        st.download_button("Download session locations KML",user_sites_kml(r,p),"private_session_sites.kml",mime="application/vnd.google-earth.kml+xml")
    st.caption("A point on the map is not evidence of a causal association.")
def sm004():
    heading(4);st.warning("Archive reference, not a source-confirmed natural earthquake waveform for this case.")
    t=signal("sm4");details(t);show(waveform(t));st.dataframe(station_comparison([t]))
    if traces():st.caption("Authorized source-labelled recordings can be reviewed via SM005–SM009. Source labels remain operator claims.")
def sm005():
    heading(5);st.info("No mining-related waveform is bundled. Upload original data; the file contents cannot independently establish its source.")
    st.write("Accepted: MiniSEED 2 or strict timestamped CSV (regular samples).")
    st.code("station_id,channel,timestamp_utc,value,unit",language="text")
    f=intake("Authorized waveform",["mseed","msd","csv"],"sm5")
    if f and st.button("Load waveform"):
        try:
            st.session_state["sm_traces"]=import_traces(f.getvalue(),"CSV" if f.name.lower().endswith(".csv") else "MiniSEED 2");st.session_state["sm_wave_hash"]=sha(f.getvalue())
        except ValueError as e:st.error(str(e))
    if st.button("Clear waveform records"):st.session_state.pop("sm_traces",None);st.session_state.pop("sm_wave_hash",None)
    if not traces():st.caption("Waiting for authorized recordings.");return
    ts=traces();i=st.selectbox("Trace",range(len(ts)),format_func=lambda i:ts[i]["id"]);details(ts[i]);show(waveform(ts[i]))
def sm006():
    heading(6);t=signal("sm6");details(t);a=t["values"];n=len(a)
    st.caption("Select sample windows manually. These are not automatic P or S picks and no discriminant threshold is provided.")
    pa=st.slider("Analyst P window (sample indices)",0,n,(0,max(2,n//4)),key="sm6p")
    sa=st.slider("Analyst S window (sample indices)",0,n,(n//2,n),key="sm6s")
    try:st.json(phase_windows(a,t["fs"],pa,sa))
    except ValueError as e:st.warning(str(e))
    show(waveform(t))
def sm007():
    heading(7);t=signal("sm7");details(t);show(fft(t))
def sm008():
    heading(8);t=signal("sm8");details(t);n=st.selectbox("Window length (samples)",[32,64,128,256,512],index=2);show(spectro(t,n))
def sm009():
    heading(9);ts=traces() or [archived_trace()]
    st.metric("Distinct station labels",len({t["station"] for t in ts}));st.dataframe(station_comparison(ts))
    st.warning("Station labels, timestamps and sample statistics do not establish a shared event, instrument response, or source. Local multistation files and independent picks required.")
    st.markdown("Use the existing V1.0K StationXML metadata review for response metadata consistency.")
    for t in ts[:3]:
        details(t);show(waveform(t))
def sm010():
    heading(10);r=event("sm10event");d=r["depth_km"]
    if st.checkbox("Published depth uncertainty available",key="sm10unc"):
        e=st.number_input("Reported symmetric uncertainty (km)",0.,800.,1.);res=depth_interval(d,e)
    else:res=depth_interval(d)
    st.json(res);st.warning("Depth alone cannot distinguish natural earthquake, blast or induced earthquake. Some catalogue depths may be fixed.")
    if res["lower_km"] is not None:
        fig,ax=plt.subplots(figsize=(7,2.3));ax.errorbar([d],[0],xerr=[[d-res["lower_km"]],[res["upper_km"]-d]],fmt="o",capsize=5);ax.set(xlabel="Depth (km)",yticks=[],title="Supplied arithmetic interval");show(fig)
def sm011():
    heading(11);st.caption("Visualizes an already supplied tensor. No inversion, no source classification. USE axes: r up, theta south, phi east.")
    st.warning("Default tensor is illustrative, not measured for the reported event.")
    cols=st.columns(3);x=[cols[i%3].number_input(k,value=float(v),format="%.6g",key="sm11"+k) for i,(k,v) in enumerate(zip(("Mrr","Mtt","Mpp","Mrt","Mrp","Mtp"),(1,-1,0,0,0,0)))]
    try:show(tensor(x))
    except (ValueError,ArithmeticError) as e:st.error(str(e))
def sm012():
    heading(12);m,rows=historical();st.metric("Archived reported events",len(rows));show(timeline(rows));st.dataframe(rows)
    st.caption("Historical selected USGS earthquake-only archive (2015–2025); not a complete history or mine blast catalogue.")
    with st.expander("Provenance"):st.json(m)
def sm013():
    heading(13);r=event("sm13event")
    if not sites():st.info("No authorized activity records. Import via SM002. No association computed.");return
    st.dataframe(correlations(r,sites()));st.warning("Time overlap and geographic distance are descriptive only. Origin uncertainty, completeness and independent verification are not modeled.")
def checklist(st_key="sm14"):
    current=st.session_state.get("sm_checklist",{k:STATES[0] for k,_ in CHECKS})
    selected={k:st.selectbox(label,STATES,index=STATES.index(current[k]),key=st_key+k) for k,label in CHECKS}
    st.session_state["sm_checklist"]=selected
    return selected
def sm014():
    heading(14);st.caption("Operator-declared evidence availability, not an authentication result or probability score.")
    st.dataframe(evidence_status(checklist()))
def sm015():
    heading(15);r=event("sm15event");c1,c2,c3=st.columns(3)
    c1.metric("Bulletin claims",len(reports()));c2.metric("Activity records",len(sites()));c3.metric("Uploaded waveform traces",len(traces()))
    st.warning("Physical source: not independently established.")
    _,h=historical();show(map_points(r,site_points(sites()),h));states=st.session_state.get("sm_checklist",{k:STATES[0] for k,_ in CHECKS})
    res=assessment(states);st.dataframe(res["items"]);st.write(res["conclusion"])
    st.write("Hypotheses for expert review: natural earthquake; direct industrial blast; mining-induced earthquake; other/unknown.")
    audit=dict(version="SEISMIC-MINING-V1.0A",**res,bulletin_claim_count=len(reports()),operator_activity_count=len(sites()),uploaded_trace_count=len(traces()))
    st.download_button("Download neutral review summary JSON (no private records)",json.dumps(audit,indent=2),"seismic_review_summary.json")
    st.download_button("Download offline Google Earth research KMZ",(ROOT/"google_earth/seismic_mining/mining_evidence_review.kmz").read_bytes(),"mining_evidence_review.kmz")

"""Streamlit evidence review, CPU-rendered charts; no WebGL or autonomous classifier."""
import io
import json
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from .evidence import (ROOT,FIXTURES,AUTHORITY_LINKS,CHECKLIST,bundled_reports,
    read_uploaded_reports,summary,compare,report_rows,digest,waveform_from_bytes,coverage,MAX_REPORT_BYTES,MAX_WAVE_BYTES)
from .exports import public_case_kml

def heading(title):
    st.title(title)
    st.caption("SEISMIC-V1.0J · Regional seismic evidence review")
    st.info("Research only. Supplied reports are not independently verified. No earthquake prediction, hazard alert or automatic earthquake-versus-blast decision.")

def links():
    for name,url in AUTHORITY_LINKS:
        st.markdown(f"[{name}]({url})")

def case_card():
    r=report_rows(bundled_reports())[0]
    a,b,c=st.columns(3)
    a.metric("Reported magnitude",f"{r['magnitude']:.1f}")
    b.metric("Reported depth",f"{r['depth_km']:.0f} km")
    c.metric("Supplied review status",r["review_status"])
    st.write("Origin (IST):",r["origin_ist"]," | UTC:",r["origin_utc"])
    st.write(f"Reported epicentre: {r['latitude']:.3f}° N, {r['longitude']:.3f}° E")
    st.warning("Physical source: not independently established. No actual event waveform supplied.")
    st.caption(r["source"])

def comparison_table(rows):
    st.dataframe(pd.DataFrame(report_rows(rows)),hide_index=True,use_container_width=True)
    if len(rows)>=2:
        ids=[r["report_id"] for r in rows]
        left=st.selectbox("First report",ids,key="j_left")
        right=st.selectbox("Second report",ids,index=1,key="j_right")
        if left==right:
            st.warning("Select two different reports.")
        else:
            a,b=[next(r for r in rows if r["report_id"]==i) for i in (left,right)]
            cmp=compare(a,b)
            x,y,z=st.columns(3)
            x.metric("Time difference",f"{cmp['absolute_origin_delta_s']:.3f} s")
            y.metric("Location separation",f"{cmp['epicentre_separation_km']:.2f} km")
            z.metric("Magnitude difference",f"{cmp['absolute_reported_magnitude_delta']:.2f}")
            st.write("Reported depth difference (km):",cmp["absolute_reported_depth_delta_km"])
            st.write("Magnitude type comparable:",cmp["magnitude_type_comparable"])
            st.caption("Numerical similarity does not establish event identity, agreement, classification or causation.")

def uploaded_reports():
    if not st.checkbox("I have permission to process these reports; uploaded claims remain unverified"):
        return []
    f=st.file_uploader("Report JSON (template schema; max 256 KB)",type=["json"])
    if f is None: return []
    if f.size>MAX_REPORT_BYTES:
        st.warning("Report file exceeds the size cap."); return []
    try:
        raw=f.getvalue(); rows=read_uploaded_reports(raw)
        st.caption("SHA-256 of upload: "+digest(raw))
        return rows
    except ValueError as exc:
        st.warning(str(exc)); return []

def download_template():
    st.download_button("Download report JSON template", (FIXTURES/"report_template.json").read_bytes(),"report_template.json","application/json")

def case_page():
    heading("Regional seismic event verification")
    case_card()
    st.subheader("Source records")
    comparison_table(bundled_reports())
    st.write(summary(bundled_reports())["reported_summary"])
    st.download_button("Download reported event KML",public_case_kml(),"dakshina_kannada_reported_event.kml","application/vnd.google-earth.kml+xml")
    links()

def industrial_page():
    heading("Earthquake and industrial activity report comparison")
    st.write("Compare documented statements, not presumed causes. Record any official local investigation separately. A Reviewed label, a timestamp, a reported depth, or a loud sound does not establish physical origin.")
    download_template()
    rows=uploaded_reports()
    if rows:
        comparison_table(rows)
        st.write(summary(rows)["reported_summary"])
    else:
        st.write("No authorized industrial-activity report supplied. No blast association asserted.")
    links()

def waveform_page():
    heading("Multi-station seismogram viewer")
    st.warning("No actual waveform for the December event is bundled. The example below is synthetic and unrelated.")
    st.download_button("Download example CSV", (FIXTURES/"synthetic_waveform_schema.csv").read_bytes(),"synthetic_waveform_schema.csv","text/csv")
    mode=st.radio("Data mode",["Synthetic format example","Authorized waveform CSV"])
    if mode=="Synthetic format example":
        raw=(FIXTURES/"synthetic_waveform_schema.csv").read_bytes()
        label="SYNTHETIC FORMAT EXAMPLE — not event data"
    else:
        if not st.checkbox("I have permission to process this waveform"):
            st.write("Upload disabled until permission is acknowledged."); return
        f=st.file_uploader("Waveform CSV, max 3 MB / 20,000 samples / 12 traces",type=["csv"])
        if not f: st.write("Waiting for waveform file."); return
        if f.size>MAX_WAVE_BYTES: st.warning("Waveform file exceeds size cap."); return
        raw=f.getvalue()
        label="OPERATOR UPLOAD — source and event association unverified"
    try:
        traces=waveform_from_bytes(raw)
    except ValueError as exc:
        st.warning(str(exc)); return
    st.caption(label)
    st.caption("SHA-256: "+digest(raw))
    st.dataframe(pd.DataFrame([coverage(t) for t in traces]),hide_index=True,use_container_width=True)
    st.caption("Cadence outliers are descriptive only. Markers show observed samples; no interpolation across gaps, no response correction, no phase or source classification.")
    fig,axes=plt.subplots(len(traces),1,figsize=(10,max(2.2,len(traces)*1.9)),squeeze=False,constrained_layout=True)
    for ax,t in zip(axes.ravel(),traces):
        samples=t["samples"]
        x=[(a-samples[0][0]).total_seconds() for a,b in samples]
        ax.scatter(x,[b for a,b in samples],s=5,c="#126782")
        ax.set_title(f"{t['station_id']} / {t['channel']}",fontsize=10)
        ax.set_ylabel(t["unit"]); ax.set_xlabel("Seconds after trace start")
    st.pyplot(fig); plt.close(fig)

def depth_page():
    heading("Seismic source depth evidence")
    case_card()
    st.write("Reported depth values may be fixed, rounded or estimated. The supplied records do not provide uncertainty or a depth method. They are not a test of natural versus artificial origin.")
    rows=bundled_reports()
    st.dataframe(pd.DataFrame([{"Report":r["report_id"],"Reported depth (km)":r["depth_km"],"Method":"Not supplied","Uncertainty":"Not supplied"} for r in rows]),hide_index=True)
    fig,ax=plt.subplots(figsize=(8,3),layout="constrained")
    ax.scatter(["User bulletin","Media report"],[5,5],s=70,color="#126782")
    ax.set_ylim(10,0); ax.set_ylabel("Reported depth (km)"); ax.grid(axis="y",alpha=.3)
    ax.set_title("Metadata comparison — not a depth inversion")
    st.pyplot(fig); plt.close(fig)

def evidence_page():
    heading("Waveform evidence review")
    st.write("This checklist records only your own review progress; it is not an evidence score or authority certification.")
    done=[item for i,item in enumerate(CHECKLIST) if st.checkbox(item,key=f"j_check_{i}")]
    st.write(f"Items checked by operator: {len(done)} of {len(CHECKLIST)}")
    st.warning("Checking every item does not establish a classification. Obtain specialist findings and the source bulletin.")
    st.download_button("Download checklist (operator-declared)",json.dumps({"checked_items":done,"independently_verified":False,"classification":"Unestablished"},indent=2),"review_checklist.json","application/json")

def bulletin_page():
    heading("NCS and KSNDMC bulletin comparison")
    st.write("Open official portals; obtain the specific bulletin and enter its details in the JSON template. No credentials, scraping or automatic provider fetch is included.")
    links()
    download_template()
    rows=uploaded_reports()
    if rows:
        if len({r["report_id"] for r in bundled_reports()+rows})!=len(bundled_reports()+rows):
            st.warning("Uploaded IDs collide with bundled report IDs; use unique IDs.")
            return
        comparison_table(bundled_reports()+rows)
        st.write(summary(bundled_reports()+rows)["reported_summary"])
    else: comparison_table(bundled_reports())

def geology_page():
    heading("Regional geological context")
    st.write("The reported area lies within the Indian plate. Regional tectonic context is not evidence that a specific fault caused this event.")
    for name,caption in [("south_asia_plate_boundaries.png","Regional plate-boundary context (not local fault mapping)."),("tectonic_context.png","Educational Karnataka tectonic context."),("intraplate_cross_section.png","Illustrative intraplate cross-section; not an event-specific model.")]:
        p=ROOT/"data/seismic/assets"/name
        if p.is_file():st.image(str(p),caption=caption)
    st.caption("Inherited educational graphics and PB2002 boundary attribution/license are in data/seismic/assets. No new fault location, active structure or depth inferred.")
    st.download_button("Open reported location in Google Earth Pro",public_case_kml(),"dakshina_kannada_reported_event.kml","application/vnd.google-earth.kml+xml")

def provenance_page():
    heading("Seismic event data provenance")
    raw=(FIXTURES/"reports.json").read_bytes()
    st.write("Bundled records: transcribed user message and prior media-attributed report. No raw observations or official event identifier supplied.")
    st.code(digest(raw))
    st.caption("SHA-256 verifies exact bundled bytes only; not authenticity or geological cause.")
    st.dataframe(pd.DataFrame(report_rows(bundled_reports())),hide_index=True)
    st.download_button("Download immutable input copy",raw,"reports.json","application/json")
    st.write(summary(bundled_reports()))

def classification_page():
    heading("Expert classification status")
    st.write("Record a statement received from a qualified authority. This app cannot authenticate the reviewer or establish the event source.")
    status=st.selectbox("Operator-declared report wording",["Not provided","Earthquake reported","Non-earthquake reported","Indeterminate / unresolved"])
    authority=st.text_input("Authority named in document",max_chars=100)
    identifier=st.text_input("Document / event reference",max_chars=100)
    st.warning("Independent source verification: not established.")
    if status!="Not provided" and authority.strip() and identifier.strip():
        st.download_button("Download operator-declared status",json.dumps({"declared_status":status,"declared_authority":authority,"declared_reference":identifier,"independently_verified":False},indent=2),"declared_review.json","application/json")
    else:
        st.caption("A named document and reference are needed before exporting a declared status.")

def console_page():
    heading("Integrated seismic investigation dashboard")
    case_card()
    comparison_table(bundled_reports())
    st.subheader("Evidence status")
    st.dataframe(pd.DataFrame([
      ("User-supplied reviewed bulletin","Available, not independently retrieved"),
      ("Earlier media-attributed record","Available, secondary"),
      ("Official event identifier / bulletin URL","Not supplied"),
      ("Actual regional waveforms","Not supplied"),
      ("Source mechanism or authority-type statement","Not supplied"),
      ("Verified physical source","Unestablished")],columns=["Evidence","Current status"]),hide_index=True)
    st.download_button("Download public report KML",public_case_kml(),"dakshina_kannada_reported_event.kml","application/vnd.google-earth.kml+xml")
    links()

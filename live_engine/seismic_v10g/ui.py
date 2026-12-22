"""V1.0G dashboard. Read-only gateway calls; destructive maintenance is CLI only."""
import os,time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
from .demo import demo_client,FIX,NOW
from .quality import continuity,receipt_order,health,waveform_spectrum,timed_read
from .evidence import clock_rows,calibration_rows
from .archive import audit,preview
from .exports import quality_kml,metrics_csv
from live_engine.seismic_v10f.schema import iso
from live_engine.seismic_v10f.client import GatewayClient
from live_engine.seismic_v10f.ui import guard,table,figure,mapplot,waveplot

def source():
    selection=st.radio("Data source",["Bundled quality demonstration","Configured remote gateway"],key="v10g-source")
    if selection.startswith("Bundled"):
        st.info("Historical ANMO waveform and synthetic Chikkamagaluru, Hassan and Sakleshpur records. No live local sensors.")
        return demo_client(),True
    st.warning("Remote records are operator-declared. Restrict the app to authorized users; the read token grants access to all records.")
    url=os.getenv("SEISMIC_GATEWAY_URL");token=os.getenv("SEISMIC_READ_TOKEN")
    try:
        url=url or st.secrets.get("SEISMIC_GATEWAY_URL")
        token=token or st.secrets.get("SEISMIC_READ_TOKEN")
    except Exception:pass
    if not url or not token:
        st.info("Set SEISMIC_GATEWAY_URL and SEISMIC_READ_TOKEN in Streamlit secrets.")
        return None,False
    st.button("Refresh gateway")
    return GatewayClient(url,token),False

def pick(c):
    r=c.stations();st.caption("Gateway as-of UTC: "+iso(r["server_time"]))
    by={s["station_id"]:s for s in r["stations"] if s["latest"]}
    if not by:st.info("No stations with archived waveforms.");return None
    ids=list(by);i=ids.index("DEMO-CHIKKAMAGALURU") if "DEMO-CHIKKAMAGALURU" in ids else 0
    return by[st.selectbox("Station",ids,index=i,format_func=lambda s:by[s]["label"])]

def header(title):
    st.title(title);st.caption("Research instrument diagnostics • not earthquake prediction, ground-motion warning, or certified calibration.")

def selected(c):
    r=pick(c)
    if not r:return None
    n=st.slider("Maximum recent archive windows",1,8,3)
    hs=c.history(r["station_id"],limit=n)
    if not hs:st.info("No archive windows.");return None
    return continuity([c.waveform(r["station_id"],h["packet_id"])["packet"] for h in hs])

def coverage(q):
    a,b,c=st.columns(3)
    a.metric("Selected-grid coverage",f"{q['coverage_pct']:.2f}%")
    b.metric("Unique sample ticks",q["unique_samples"])
    c.metric("Missing sample ticks",q["missing_samples"])
    a,b=st.columns(2);a.metric("Repeated sample occurrences",q["overlap_samples"]);b.metric("Conflicting sample ticks",q["conflict_ticks"])
    st.write("Source:",q["source_kind"],"• Windows:",q["windows"],"• Rate (Hz):",q["rate_hz"])
    st.caption("Within earliest-to-latest selected sample span only. Overlap is counted once; conflicts are flagged, not resolved. Coverage is not station uptime.")

def gaps(q):
    if q["gaps"]:
        rows=[dict(start_utc=iso(g["start_utc_epoch"]),end_utc=iso(g["end_utc_epoch"]),missing_samples=g["missing_samples"],missing_duration_s=g["missing_duration_s"]) for g in q["gaps"]]
        table(rows);st.download_button("Download gap CSV",metrics_csv(rows),"selected_gaps.csv","text/csv")
    else:st.success("No missing ticks within the selected sample grid.")
    if q["gap_list_truncated"]:st.warning("First 1000 gap intervals displayed; total count includes all gaps.")

@guard
def sequence_page():
    header("Seismic packet receipt-order monitor");c,_=source()
    if not c:return
    r=pick(c)
    if not r:return
    n=st.slider("Latest windows to inspect",1,100,30)
    q=receipt_order(c.history(r["station_id"],limit=n))
    st.metric("Older sample-end windows received late",sum(x["archive_out_of_order"] is True for x in q))
    table([dict(x,received=iso(x["received"]),sample_start=iso(x["sample_start"]),sample_end=iso(x["sample_end"])) for x in q])
    st.caption("V1.0F stores payload hashes, not sensor transport sequence counters. Identifies sample-end order within selected windows, not dropped transport packets. Receipt ties indeterminate.")

@guard
def clock_page():
    header("GPS / NTP / PTP clock quality evidence")
    u=st.file_uploader("Operator clock evidence CSV",type="csv")
    age=st.number_input("Maximum evidence age (seconds)",min_value=60,value=3600)
    tolerance=st.number_input("Maximum absolute offset plus uncertainty (ms)",min_value=.001,value=5.)
    raw=u.getvalue() if u else (FIX/"synthetic_clock_evidence.csv").read_bytes()
    if not u:st.info("Synthetic demonstration, historical reference time. No live GPS/NTP lock measurement.")
    q=clock_rows(raw,time.time() if u else NOW,not bool(u),age,tolerance);table(q)
    st.download_button("Download example CSV",(FIX/"synthetic_clock_evidence.csv").read_bytes(),"clock_example.csv","text/csv")
    st.caption("Thresholds are configurable research checks, not timing certification. Collect actual offset, uncertainty and synchronization state independently.")

@guard
def continuity_page():
    header("Waveform continuity analysis");c,_=source()
    if not c:return
    q=selected(c)
    if not q:return
    coverage(q)
    fig,ax=plt.subplots(figsize=(7,2.8),layout="constrained")
    ax.barh(["Selected interval"],[q["unique_samples"]],color="#327c8a",label="Unique ticks")
    ax.barh(["Selected interval"],[q["missing_samples"]],left=[q["unique_samples"]],color="#d98c31",label="Missing")
    ax.set_xlabel("Expected sample ticks");ax.legend();figure(fig)
    gaps(q)

@guard
def missing_page():
    header("Missing sample detection");c,_=source()
    if not c:return
    q=selected(c)
    if not q:return
    st.metric("Missing intervals",q["gap_count"]);coverage(q);gaps(q)

@guard
def calibration_page():
    header("Instrument calibration evidence registry")
    u=st.file_uploader("Operator calibration metadata CSV",type="csv")
    if not u:st.info("Synthetic calibration metadata only — not a real calibration certificate.")
    raw=u.getvalue() if u else (FIX/"synthetic_calibration_registry.csv").read_bytes()
    table(calibration_rows(raw,time.time() if u else NOW,not bool(u)))
    st.download_button("Download calibration example",(FIX/"synthetic_calibration_registry.csv").read_bytes(),"calibration_example.csv","text/csv")
    st.caption("Registry is a read-only validation of operator declarations. No calibration applied, no sensor response measured, no certification asserted.")

@guard
def noise_page():
    header("Waveform spectral and noise-review diagnostics");c,_=source()
    if not c:return
    r=pick(c)
    if not r:return
    w=c.latest(r["station_id"]);p=w["packet"];q=waveform_spectrum(p);waveplot(w)
    a,b=st.columns(2);a.metric("Longest contiguous segment",q["segment_samples"]);b.metric("RMS about mean",f"{q['rms_about_mean']:.5g} {p['units']}")
    st.write("Excluded samples:",q["excluded_samples"],"• Frequency resolution (Hz):",q["frequency_resolution_hz"])
    fig,ax=plt.subplots(figsize=(8,3.4),layout="constrained")
    ax.plot(q["frequency_hz"],q["psd"],color="#327c8a");ax.set(xlabel="Frequency (Hz)",ylabel=q["units"],title="Welch PSD — longest contiguous segment");ax.grid(alpha=.2);figure(fig)
    st.caption("May contain actual signal, noise and instrument effects. No noise-only interval or response calibration verified; counts remain counts.")

@guard
def health_page():
    header("Station telemetry health");c,_=source()
    if not c:return
    a=st.number_input("Heartbeat age threshold (s)",min_value=1,value=120)
    b=st.number_input("Sample / receipt age threshold (s)",min_value=1,value=300)
    d=c.stations();st.caption("Gateway as-of UTC: "+iso(d["server_time"]))
    rows=[health(r,a,b) for r in d["stations"]];table(rows)
    st.download_button("Download station quality CSV",metrics_csv(rows),"station_health.csv","text/csv")

@guard
def latency_page():
    header("Gateway request and upload-delay diagnostics");c,demo=source()
    if not c:return
    if demo:st.info("Bundled archive has simulated receipts; no network timing measured.")
    elif st.button("Measure 3 read-only requests"):
        table(timed_read(c,3))
        st.caption("Measured at Streamlit server, includes request, connection, server processing and transfer. Not one-way sensor network latency.")
    r=pick(c)
    if r:
        table([dict(packet_id=x["packet_id"],sample_end_to_receipt_s=x["sample_end_to_receipt_s"]) for x in receipt_order(c.history(r["station_id"],limit=30))])
        st.caption("Gateway receipt minus sample end includes buffering, replay and clock offset, not pure network latency.")

@guard
def retention_page():
    header("Database retention management");c,demo=source()
    if not c:return
    q=c.stats()
    st.metric("Logical payload bytes",q["payload_bytes"]);st.progress(min(1.,q["payload_bytes"]/q["quota_bytes"]))
    if demo:
        age=st.slider("Retain receipts newer than seconds (demo reference)",0,600,30)
        st.json(preview(FIX/"quality_demo.sqlite",NOW-age))
    else:st.info("Exact retention preview requires the gateway's local database. No remote delete or retention action exposed.")
    st.code("python -m scripts.maintain_seismic_v10g preview --db data/seismic_v10f/runtime/archive.sqlite --cutoff-utc 2026-01-01T00:00:00Z",language="bash")
    st.caption("Illustrative cutoff only. Older receipts are candidates except the latest sample window per station. Logical bytes are not physical disk reclamation.")

@guard
def backup_page():
    header("Archive backup and restoration")
    st.info("Maintenance is performed only by an authorized gateway operator. Stop gateway and publisher before maintenance. Backups contain sensitive station records and token hashes.")
    st.subheader("Bundled demonstration archive");st.json(audit(FIX/"quality_demo.sqlite"))
    st.code("python -m scripts.maintain_seismic_v10g backup --db data/seismic_v10f/runtime/archive.sqlite --out private_backup.sqlite",language="bash")
    st.code("python -m scripts.maintain_seismic_v10g restore --db private_backup.sqlite --out restored_archive.sqlite",language="bash")
    st.caption("Both commands require a new destination. Restored stations are disabled until credentials are rotated. Do not commit archives or backups.")

@guard
def regional_page():
    header("Regional station quality dashboard");c,_=source()
    if not c:return
    d=c.stations();figure(mapplot(d["stations"]));table([health(r) for r in d["stations"]])
    st.download_button("Download opt-in station quality KML",quality_kml(d["stations"],d["server_time"]),"regional_station_quality.kml","application/vnd.google-earth.kml+xml")
    st.caption("Registry locations are operator-declared; demo town centres are not instrument locations.")

@guard
def console_page():
    header("Integrated seismic network diagnostics");c,demo=source()
    if not c:return
    auto=st.checkbox("Refresh summary every 30 seconds while page is open",value=False,disabled=demo)
    @st.fragment(run_every="30s" if auto else None)
    def summary():
        try:
            d=c.stations();q=c.stats();a,b,e=st.columns(3)
            a.metric("Registered stations",q["stations"]);b.metric("Stored windows",q["packets"]);e.metric("Stations with snapshots",sum(r["latest"] is not None for r in d["stations"]))
            st.caption("As-of gateway UTC: "+iso(d["server_time"]));rows=[health(r) for r in d["stations"]]
            table(rows);figure(mapplot(d["stations"]))
            st.download_button("Download health CSV",metrics_csv(rows),"quality.csv","text/csv")
        except Exception:st.error("Gateway read failed; check credentials, HTTPS and service availability.")
    summary()
    st.caption("Auto-refresh runs only for active Streamlit sessions; it is not the background acquisition process.")

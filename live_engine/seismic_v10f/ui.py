"""Read-only Streamlit interface. Remote access explicitly selected, credentials server-side."""
import os,json
import numpy as np,pandas as pd,streamlit as st,matplotlib.pyplot as plt
from .demo import DemoClient,FIX
from .client import GatewayClient,GatewayError
from .schema import iso,DEMO_KINDS
from .processing import synchronize,accelerometer_csv
from .exports import stations_kml
from live_engine.seismic_v10d.sources import archive
from live_engine.seismic_v10d.cartography import draw_coastlines
WARNING="Research data only. Not an earthquake warning or prediction system."
def failure(e):st.error(f"{type(e).__name__}: {e}" if isinstance(e,(ValueError,GatewayError)) else "Data unavailable. Check gateway configuration and logs.")
def choose():
    mode=st.radio("Data source",["Bundled demonstration","Configured remote gateway"])
    if mode.startswith("Bundled"):
        st.info("DEMONSTRATION ONLY: historical ANMO recording, simulated Karnataka-area waveforms, simulated receipt and heartbeat times.")
        return DemoClient()
    st.warning("Remote records and locations are declared by authenticated senders, not independently verified. Never expose private data using a public Streamlit app.")
    try:
        url=os.environ.get("SEISMIC_GATEWAY_URL");key=os.environ.get("SEISMIC_READ_TOKEN")
        if not url or not key:
            try:url=url or st.secrets["SEISMIC_GATEWAY_URL"];key=key or st.secrets["SEISMIC_READ_TOKEN"]
            except Exception:pass
        if not url or not key:st.info("Set SEISMIC_GATEWAY_URL and SEISMIC_READ_TOKEN in app secrets.");return None
        st.button("Refresh gateway")
        return GatewayClient(url,key)
    except Exception as e:failure(e);return None
def page_title(title):
    st.title(title);st.caption(WARNING)
def table(rows):st.dataframe(pd.DataFrame(rows),hide_index=True)
def figure(fig):st.pyplot(fig);plt.close(fig)
def registry(c):
    d=c.stations();st.caption("Gateway as-of UTC: "+iso(d["server_time"]));return d
def pick(rows,label="Station",key=None):
    if not rows:st.info("No registered station.");return None
    by={r["station_id"]:r for r in rows}
    return by[st.selectbox(label,list(by),format_func=lambda x:by[x]["label"],key=key)]
def status_table(rows):
    return [dict(station_id=r["station_id"],source=r["source_kind"],location_basis=r["location_basis"],enabled=r["enabled"],archive_snapshots=r["archive_count"],heartbeat_age_s=r["heartbeat_age_s"],receipt_age_s=r["receipt_age_s"],sample_age_s=r["sample_age_s"]) for r in rows]
def waveplot(w):
    p=w["packet"];t=np.asarray(p["t"]);x=np.asarray(p["x"]);fig,ax=plt.subplots(figsize=(9,3.4),layout="constrained")
    cut=np.flatnonzero(np.diff(t)*p["rate_hz"]>1.005)+1
    for idx in np.split(np.arange(len(t)),cut):ax.plot(t[idx]-t[0],x[idx],color="#207a8c",lw=.8,marker="." if len(idx)==1 else None)
    ax.set(title=p["stream_id"]+" — "+p["source_kind"],xlabel="Elapsed from first sample (s)",ylabel=p["units"]);ax.grid(alpha=.2);figure(fig)
def wavecsv(w):
    p=w["packet"];return pd.DataFrame({"time_utc":[iso(x) for x in p["t"]],"value":p["x"],"units":p["units"],"source_kind":p["source_kind"]}).to_csv(index=False)
def mapplot(rows,regional=True):
    fig,ax=plt.subplots(figsize=(9,4.8),layout="constrained");draw_coastlines(ax)
    ax.set(xlim=(72,81) if regional else (-180,180),ylim=(8,19) if regional else (-90,90),xlabel="Longitude (°)",ylabel="Latitude (°)",title="Registry locations — not verified operational stations")
    for r in rows:
        if regional and not (72<=r["lon"]<=81 and 8<=r["lat"]<=19):continue
        ax.scatter(r["lon"],r["lat"],s=55,marker="^" if r["demo"] else "o",color="#19758c" if r["demo"] else "#b47824")
        offset=(5,6) if "HASSAN" in r["station_id"] else (5,-12)
        ax.annotate(r["station_id"],(r["lon"],r["lat"]),xytext=offset,textcoords="offset points",fontsize=8)
    ax.grid(alpha=.16);return fig
def guard(fn):
    def run():
        try:fn()
        except Exception as e:failure(e)
    return run
@guard
def gateway_page():
    page_title("Remote seismic data gateway");c=choose()
    if not c:return
    d=c.stats();cols=st.columns(3);cols[0].metric("Registered stations",d["stations"]);cols[1].metric("Archived snapshots",d["packets"]);cols[2].metric("Payload storage (bytes)",d["payload_bytes"])
    st.code("python -m scripts.serve_seismic_v10f",language="bash")
    st.write("One persistent SQLite host, HTTPS reverse proxy for remote use, read-only Streamlit credentials. Station registration and ingestion are performed by separate command-line tools.")
@guard
def registration_page():
    page_title("Regional station registration");c=choose()
    if not c:return
    d=registry(c);table([{k:r[k] for k in ("station_id","label","stream_id","source_kind","location_basis","lat","lon","publish_kml","enabled")} for r in d["stations"]])
    st.caption("Read-only registry. Registration requires an administrator on the gateway CLI. Locations must be authorized and may be illustrative.")
    sample=(FIX/"register_DEMO-HASSAN.json").read_text()
    st.download_button("Download synthetic registration template",sample,"register_demo.json","application/json")
    st.code("python -m scripts.manage_seismic_v10f register --station-file register_demo.json",language="bash")
@guard
def ingestion_page():
    page_title("Seismic telemetry ingestion");c=choose()
    if not c:return
    d=registry(c);r=pick(d["stations"])
    if r and r["latest"]:
        st.json(r["latest"]);st.caption("A snapshot may overlap earlier snapshots; the total stored samples is not a unique continuous sample count.")
    st.code("python -m scripts.publish_seismic_v10f --station-id YOUR_STATION --watch",language="bash")
    st.write("Publisher authenticates with its own station credential and uploads only explicit local snapshots; receiver validates source class, stream ID, units, sample cadence and body limits.")
@guard
def database_page():
    page_title("Waveform database");c=choose()
    if not c:return
    d=c.stats();st.metric("Archive snapshots",d["packets"]);st.progress(min(1.,d["payload_bytes"]/max(1,d["quota_bytes"])),text=f'{d["payload_bytes"]:,} / {d["quota_bytes"]:,} payload bytes')
    rows=registry(c)["stations"];table(status_table(rows));r=pick(rows)
    if r and r["latest"]:waveplot(c.latest(r["station_id"]))
@guard
def history_page():
    page_title("Historical waveform archive");c=choose()
    if not c:return
    r=pick(registry(c)["stations"])
    if not r:return
    offset=st.number_input("Archive offset",0,10000,0,step=30);h=c.history(r["station_id"],30,int(offset))
    table(h)
    if h:
        pid=st.selectbox("Snapshot", [x["packet_id"] for x in h],format_func=lambda a:next(iso(x["sample_end"])+" / "+a[:12] for x in h if x["packet_id"]==a))
        w=c.waveform(r["station_id"],pid);waveplot(w);st.download_button("Download CSV",wavecsv(w),"waveform.csv","text/csv")
    else:st.info("No snapshots in selected page.")
@guard
def heartbeat_page():
    page_title("Station heartbeat monitoring");c=choose()
    if not c:return
    d=registry(c);limit=st.slider("Heartbeat recency threshold (seconds)",30,600,90)
    rows=[]
    for r in d["stations"]:
        age=r["heartbeat_age_s"];status="disabled" if not r["enabled"] else ("not received" if age is None else ("recent receipt" if 0<=age<=limit else "stale / clock mismatch"))
        rows.append(dict(station_id=r["station_id"],heartbeat_age_s=age,receipt_status=status,source_kind=r["source_kind"]))
    table(rows);st.info("Heartbeat confirms gateway receipt of an authenticated request only; it does not establish sensor health or ground motion.")
@guard
def freshness_page():
    page_title("Sample freshness monitoring");c=choose()
    if not c:return
    d=registry(c);table(status_table(d["stations"]));st.caption("Sample age is based on waveform timestamp. Receipt age is based on gateway clock. Recent upload or heartbeat does not make historical observations live.")
    for r in d["stations"]:
        if r["latest"]:st.write(r["label"]+" — latest sample "+iso(r["latest"]["sample_end"])+"; "+r["source_kind"])
@guard
def synchronize_page():
    page_title("Multi-station synchronized visualization");c=choose()
    if not c:return
    rows=[r for r in registry(c)["stations"] if r["latest"]]
    if len(rows)<2:st.info("At least two archived stations required.");return
    ids=[r["station_id"] for r in rows];pref=[x for x in ids if x.startswith("DEMO-")]
    a=st.selectbox("First station",ids,index=ids.index(pref[0]) if pref else 0)
    rest=[x for x in ids if x!=a];b=st.selectbox("Second station",rest,index=rest.index(pref[1]) if len(pref)>1 and pref[1] in rest else 0)
    pa,pb=c.latest(a)["packet"],c.latest(b)["packet"];q=synchronize(pa,pb);st.metric("Common sample timestamps",q["samples"]);st.write("Descriptive Pearson r:",q["pearson_r"])
    fig,ax=plt.subplots(figsize=(9,3.4),layout="constrained")
    t=q["t"];rate=pa["rate_hz"];cut=np.flatnonzero(np.diff(t)*rate>1.005)+1
    for i,ix in enumerate(np.split(np.arange(len(t)),cut)):
        ax.plot(t[ix]-t[0],q["a"][ix],label=a if i==0 else None,c="#207a8c");ax.plot(t[ix]-t[0],q["b"][ix],label=b if i==0 else None,c="#a47027")
    ax.set(xlabel="Elapsed (s)",ylabel=q["units"]);ax.legend();ax.grid(alpha=.2);figure(fig)
    st.caption("Exact common sample grid within numerical tolerance; no interpolation, earthquake localization or causal inference.")
@guard
def events_page():
    page_title("Seismic event research dashboard");c=choose()
    if not c:return
    reg=registry(c);catalogue=archive("usgs_recent")
    st.subheader("Independent historical USGS rolling catalogue snapshot");st.metric("Catalogue records returned",len(catalogue["events"]));st.json(catalogue["meta"]);table(catalogue["events"])
    st.subheader("Gateway station registry");table(status_table(reg["stations"]))
    st.warning("No event-to-waveform association or prediction is inferred. Zero catalogue records does not establish absence of seismic activity.")
@guard
def accelerometer_page():
    page_title("Regional accelerometer CSV integration")
    st.caption("Local validation only. User-provided SI acceleration calibration is not independently verified. No raw ADC conversion.")
    u=st.file_uploader("Calibrated CSV (time_utc, east_m_s2, north_m_s2, up_m_s2)",type=["csv"])
    if u:
        raw=u.getvalue();stream=st.text_input("Exact NSLC","XX.HAS01.00.HNZ");rate=st.number_input("Sampling rate (Hz)",.01,1000.,40.);axis=st.selectbox("Component",["up","east","north"])
        if not st.checkbox("I have verified the selected component is calibrated in m/s² and timestamps are synchronized"):return
    else:raw=(FIX/"synthetic_acceleration.csv").read_bytes();stream="XX.HAS01.00.HNZ";rate=40.;axis="up";st.info("Synthetic example, not recorded ground motion.")
    p=accelerometer_csv(raw,stream,axis,rate,not bool(u));waveplot({"packet":p});st.metric("Validated samples",len(p["x"]))
    st.download_button("Download validated JSON payload",json.dumps(p,separators=(",",":")),"acceleration_payload.json","application/json")
@guard
def kml_page():
    page_title("Google Earth remote station export");c=choose()
    if not c:return
    d=registry(c);rows=[r for r in d["stations"] if r["publish_kml"]]
    st.metric("Opt-in station locations",len(rows));figure(mapplot(rows,False))
    st.caption("Only explicitly opt-in locations. KML contains no authentication token. Download locally; no automatic public publication.")
    st.download_button("Download station KML",stations_kml(d["stations"],d["server_time"]),"stations.kml","application/vnd.google-earth.kml+xml")
@guard
def console_page():
    page_title("Integrated cloud seismic research console");c=choose()
    if not c:return
    d=registry(c);stats=c.stats();cols=st.columns(3);cols[0].metric("Registered stations",stats["stations"]);cols[1].metric("Archive snapshots",stats["packets"]);cols[2].metric("Stations with archived data",sum(r["latest"] is not None for r in d["stations"]))
    figure(mapplot(d["stations"]));table(status_table(d["stations"]));r=pick(d["stations"])
    if r and r["latest"]:waveplot(c.latest(r["station_id"]))

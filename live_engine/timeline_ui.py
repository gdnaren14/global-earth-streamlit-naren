"""Streamlit controls for validated local or hosted temporal model archives."""
from pathlib import Path
import os
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from .timeline_archive import read_index,load_series,gaps,dt
from datetime import timedelta
from .timeline_remote import read_remote_index,load_remote_frame
from .timeline_exporter import payload_bytes,kmz
from ._core.grid import FIELDS
from ._core.render import VISIBLE
from ._core.plot import display_map
from .grid_interpolator import sample
ROOT=Path(__file__).resolve().parents[1]
HOSTED="Hosted model timeline"
LOCAL="Local model archive"
DEMO="Synthetic regression timelines"
def hosted_url():
    u=os.environ.get("TIMELINE_INDEX_URL","")
    if not u:
        try:u=st.secrets.get("TIMELINE_INDEX_URL","")
        except (FileNotFoundError,KeyError):pass
    return u
def available(mode,required_mode=None,required_layer=None):
    if mode==HOSTED:
        u=hosted_url()
        if not u:return {}
        idx=read_remote_index(u)
        if required_mode and idx["mode"]!=required_mode or required_layer and required_layer not in idx["fields"]:return {}
        return {u:idx}
    base=ROOT/("data/timeline" if mode==LOCAL else "data/demo/timeline")
    r={}
    for p in sorted(base.glob("*/index.json")):
        try:
            idx=read_index(p.parent)
            if idx["kind"]!=("model" if mode==LOCAL else "synthetic"):continue
            if required_mode and idx["mode"]!=required_mode or required_layer and required_layer not in idx["fields"]:continue
            r[str(p.parent)]=idx
        except (ValueError,OSError,KeyError):continue
    return r
@st.cache_data(ttl=300,max_entries=4,show_spinner=False)
def series(root,idx,remote):
    if remote:return idx,[load_remote_frame(root,idx,i) for i in range(len(idx["frames"]))]
    actual,frames=load_series(root)
    if actual!=idx:raise ValueError("Archive updated; reload timeline selection")
    return actual,frames
def html_view(idx,frames,key):
    folder=ROOT/"frontend";h=(folder/"timeline.html").read_text()
    h=h.replace('<link rel="stylesheet" href="timeline.css">',"<style>"+(folder/"timeline.css").read_text()+"</style>")
    b=payload_bytes(idx,frames,key).decode().replace("<","\\u003c")
    h=h.replace("</head>","<script>window.TIMELINE_DATA="+b+";</script></head>")
    for n in ("projection","scalar_overlay","wind_particles","ocean_particles","timeline"):
        h=h.replace(f'<script src="{n}.js"></script>',"<script>"+(folder/(n+".js")).read_text()+"</script>")
    components.html(h,height=650,scrolling=True)
def page(title,mode=None,layer=None):
    st.title(title)
    # Never silently convert provider mode to a demo. Choose explicit labeled demo default
    # for pages focused on forecast or ocean where no acquired sequence exists.
    opts=[LOCAL,HOSTED,DEMO]
    source=st.radio("Archive source",opts,horizontal=True,index=0)
    st.caption("UTC model valid times. Playback uses saved frames, not interpolated weather or current trajectories.")
    try:
        choices=available(source,mode,layer)
        if not choices:
            st.info("No matching validated archive. Acquire a series with the timeline CLI or explicitly select the synthetic demonstration.");return
        root=st.selectbox("Series",list(choices),format_func=lambda s:"Configured hosted timeline" if source==HOSTED else Path(s).name)
        idx=choices[root]
        if idx["kind"]=="synthetic":st.warning("SYNTHETIC mathematical regression sequence — NOT observations or provider forecast.")
        else:st.info("Archived model output. Check model run and valid timestamps; not current observations.")
        key=layer or st.selectbox("Scientific layer",[k for k in VISIBLE if k in idx["fields"]],format_func=lambda k:FIELDS[k][1])
        idx,frames=series(root,idx,source==HOSTED)
        cols=st.columns(3);cols[0].metric("Frames",len(frames));cols[1].metric("Nominal cadence",str(idx["cadence_hours"])+" h");cols[2].metric("Missing slots",sum(x["missing"] for x in gaps(idx)))
        if len(frames)==1:st.info("One genuine snapshot only; a time sequence requires additional provider frames.")
        view=st.radio("View",["Playback","Selected UTC map","Point time series"],horizontal=True)
        if view=="Playback":html_view(idx,frames,key)
        elif view=="Selected UTC map":
            t=st.selectbox("Valid UTC",[r["valid"] for r in idx["frames"]])
            i=next(i for i,r in enumerate(idx["frames"]) if r["valid"]==t)
            s=frames[i][key];st.plotly_chart(display_map(s),use_container_width=True)
            st.caption(f"Run: {s.meta.get('run_time') or 'not reported'} | Valid: {t} | {s.meta['source']}")
        else:
            lat=st.number_input("Latitude",min_value=-90.0,max_value=90.0,value=0.0)
            lon=st.number_input("Longitude",min_value=-180.0,max_value=180.0,value=0.0)
            x=[];y=[]
            for i,(r,fs) in enumerate(zip(idx["frames"],frames)):
                if i and any(g["before"]==r["valid"] for g in gaps(idx)):x.append((dt(idx["frames"][i-1]["valid"])+timedelta(hours=idx["cadence_hours"])).isoformat());y.append(None)
                val=float(sample(fs[key],lon,lat,method="nearest"));x.append(r["valid"]);y.append(val if np.isfinite(val) else None)
            fig=go.Figure(go.Scatter(x=x,y=y,mode="lines+markers",connectgaps=False))
            fig.update_layout(xaxis_title="Valid UTC",yaxis_title=FIELDS[key][0],height=380)
            st.plotly_chart(fig,use_container_width=True);st.caption("Nearest display-cell values, gaps are not filled.")
        st.download_button("Download time-enabled KMZ"+(" (synthetic)" if idx["kind"]=="synthetic" else ""),kmz(idx,frames,key,idx["kind"]=="synthetic"),("demo_" if idx["kind"]=="synthetic" else "")+key+"_timeline.kmz")
        with st.expander("Frame timestamps and provenance"):
            st.dataframe([{"Run UTC":r["run"],"Valid UTC":r["valid"],"Manifest SHA-256":r["sha256"]} for r in idx["frames"]],hide_index=True,use_container_width=True)
            st.json(idx["fields"][key])
    except Exception as e:st.error(f"Timeline unavailable: {e}")
def status():
    st.title("Timeline archive status")
    rows=[]
    for m in (LOCAL,DEMO):
        for p,idx in available(m).items():
            rows.append({"Series":Path(p).name,"Kind":idx["kind"],"Mode":idx["mode"],"Frames":len(idx["frames"]),"First UTC":idx["frames"][0]["valid"],"Last UTC":idx["frames"][-1]["valid"],"Missing slots":sum(g["missing"] for g in gaps(idx))})
    if rows:st.dataframe(rows,hide_index=True,use_container_width=True)
    else:st.info("No index found.")
    st.caption("Index status only; frame manifests and grids are checksum-validated when opened.")
    st.write("Hosted timeline configured" if hosted_url() else "Hosted playback not configured")

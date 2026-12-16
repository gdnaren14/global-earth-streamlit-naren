"""Shared Streamlit pages, including a Canvas 2D fallback for WebGL failures."""
from pathlib import Path
from datetime import datetime,timezone
import json,os
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
from ._core.grid import FIELDS
from ._core.render import VISIBLE,kmz_bytes
from ._core.plot import display_map
from ._core.store import manifest,read_field
from ._core.remote import read_manifest,read_remote_field
from .cache_manager import read_event,read_remote_event
from .frontend_payload import build
ROOT=Path(__file__).resolve().parents[1]
HIST=ROOT/"data/historical/20261214_00Z"
def url():
    val=os.environ.get("LIVE_MANIFEST_URL","")
    if not val:
        try:val=st.secrets.get("LIVE_MANIFEST_URL","")
        except (FileNotFoundError,KeyError):pass
    return val
@st.cache_data(ttl=300,show_spinner=False)
def remote_man(u):return read_manifest(u)
@st.cache_data(max_entries=60,show_spinner=False)
def checked_field(root,key,m,remote=False):
    return read_remote_field(root,key,m) if remote else read_field(root,key,m)
def mode_selector():
    return st.radio("Data source",["Bundled historical NOAA sample","Latest published provider fields"],horizontal=True)
def source(mode):
    historical=mode.startswith("Bundled")
    remote=url() if not historical else ""
    root=remote or str(HIST if historical else ROOT/"data/latest")
    m=remote_man(root) if remote else manifest(root)
    if m.get("kind") not in (None,"model"):raise ValueError("Expected real model data")
    return root,m,bool(remote)
def embed(fields,layer):
    folder=ROOT/"frontend";html=(folder/"index.html").read_text()
    html=html.replace('<link rel="stylesheet" href="styles.css">',"<style>"+(folder/"styles.css").read_text()+"</style>")
    payload=json.dumps(build(fields),allow_nan=False).replace("<","\\u003c")
    html=html.replace("</head>","<script>window.EMBEDDED_DATA="+payload+";window.INITIAL_LAYER="+json.dumps(layer)+";</script></head>")
    for name in ("projection","scalar_overlay","wind_particles","ocean_particles","controls","globe"):
        html=html.replace(f'<script src="{name}.js"></script>',"<script>"+(folder/(name+".js")).read_text()+"</script>")
    components.html(html,height=615,scrolling=True)
def info(s):
    m=s.meta
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(m["valid_time"].replace("Z","+00:00"))).total_seconds()/3600
    st.caption(f"{m['source']} • run {m['run_time']} • valid {m['valid_time']} • {m['grid_resolution_deg']}° display grid")
    if age>12:st.warning(f"Historical/stale for a live view: model valid time is {age:.1f} hours old.")
    if age<0:st.info("Forecast valid time is in the future.")
def page(layer=None,title=None,choices=None):
    st.title(title or (FIELDS[layer][1] if layer else "Global Earth live explorer"))
    mode=mode_selector()
    st.caption("Model-based scientific fields, not real-time sensor measurements. No WebGL required.")
    auto=st.checkbox("Reload published data every five minutes")
    @st.fragment(run_every=300 if auto else None)
    def content():
        if st.button("Reload data"):remote_man.clear()
        if mode.startswith("Bundled"):st.warning("Historical NOAA example: 14 December 2026, 00 UTC. Not current conditions.")
        try:
            root,m,remote=source(mode)
            available=set(m["layers"])
            key=layer or st.selectbox("Scientific layer",choices or list(VISIBLE),format_func=lambda k:FIELDS[k][1])
            if key not in available:
                st.warning("No validated provider grid for this layer in the selected store.")
                if key.startswith("pm"):st.info("Import an authorized CAMS PM2.5/PM10 file, then publish the store.")
                elif key=="ocean_speed":st.info("Import an authorized surface-current NetCDF file.")
                else:st.info("Run the acquisition scheduler and select latest published fields.")
                return
            get=lambda k:checked_field(root,k,m,remote)
            s=get(key);info(s)
            vals=s.values[np.isfinite(s.values)]
            a,b,c=st.columns(3);a.metric("Units",s.meta["units"]);b.metric("Valid grid cells",f"{len(vals):,}");c.metric("Grid maximum",f"{vals.max():.2f}")
            if st.radio("View",["Map","Animated globe"],horizontal=True)=="Map":
                st.plotly_chart(display_map(s),use_container_width=True)
            else:
                pair={"wind":("u10","v10"),"ocean_speed":("ocean_u","ocean_v")}.get(key,())
                subset={k:get(k) for k in available} if layer is None and choices is None else {key:s,**{k:get(k) for k in pair if k in available}}
                embed(subset,key)
            if key.startswith("pm"):st.caption("Ambient modeled particulate mass concentration; not AQI or personal exposure.")
            if key=="rainfall":st.caption("Instantaneous model precipitation rate, not daily accumulated rainfall.")
            if key=="wave":st.caption("Significant wave height—not maximum single-wave height.")
            u=get("u10") if key=="wind" and "u10" in available else None
            v=get("v10") if key=="wind" and "v10" in available else None
            st.download_button("Download Google Earth KMZ",kmz_bytes(s,u,v),key+".kmz")
            with st.expander("Data provenance"):st.json(s.meta)
        except Exception as e:st.error(f"Could not load validated data: {e}")
    content()
def status_page():
    st.title("Live data status")
    mode=mode_selector()
    try:
        root,m,remote=source(mode)
        rows=[]
        for k in VISIBLE:
            item=m["layers"].get(k)
            rows.append({"Layer":FIELDS[k][1],"Status":"Published" if item else "Unavailable","Valid UTC":item["meta"]["valid_time"] if item else None,"Source":item["meta"]["source"] if item else None})
        st.dataframe(rows,use_container_width=True,hide_index=True)
    except Exception as e:st.error(str(e))
    st.subheader("Provider event feeds")
    st.caption("Optional separately refreshed files; USGS worldwide earthquakes, NHC regional storms, NOAA SWPC planetary Kp. No predictions.")
    for name in ("earthquake","cyclone","space_weather"):
        with st.expander(name.replace("_"," ").title()):
            try:
                obj=read_event(ROOT/"data/historical/events_20261215",name) if mode.startswith("Bundled") else (read_remote_event(url(),name) if url() else read_event(ROOT/"data/latest",name))
                if obj:
                    st.write(obj["source"],"Retrieved UTC:",obj["retrieved_at"])
                    if obj.get("provider_time"):st.write("Provider timestamp UTC:",obj["provider_time"])
                    if mode.startswith("Bundled"):st.warning("Historical event-feed sample; not current conditions.")
                    if obj["records"]:st.dataframe(obj["records"],use_container_width=True)
                    else:st.info("Provider returned no records.")
                else:st.info("No local event snapshot. Run the events command.")
            except Exception as e:st.error(str(e))

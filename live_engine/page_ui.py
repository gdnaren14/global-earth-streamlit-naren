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
from .cams_catalog import COMPOSITION_FIELDS,SPECIES,description
from .atmospheric_composition import status as composition_status
from .grid_interpolator import sample
from .marine_catalog import OCEAN_FIELDS,TEMPERATURE_FIELDS,SALINITY_FIELDS,FIELDS as OCEAN_CATALOG,interpretation as ocean_interpretation
from .marine_live import status as marine_status
ROOT=Path(__file__).resolve().parents[1]
HIST=ROOT/"data/historical/20261214_00Z"
CAMS_DEMO=ROOT/"data/demo/cams_composition"
MARINE_DEMO=ROOT/"data/demo/marine"
HIST_MODE="Bundled historical NOAA sample"
LATEST_MODE="Latest published provider fields"
DEMO_MODE="Synthetic CAMS regression demo (not observations)"
MARINE_DEMO_MODE="Synthetic ocean regression demo (not observations)"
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
def mode_selector(include_demo=False,latest_first=False,include_marine=False):
    opts=[LATEST_MODE,HIST_MODE] if latest_first else [HIST_MODE,LATEST_MODE]
    if include_demo:opts.append(DEMO_MODE)
    if include_marine:opts.append(MARINE_DEMO_MODE)
    return st.radio("Data source",opts,horizontal=True)
def source(mode):
    if mode in (DEMO_MODE,MARINE_DEMO_MODE):
        demo=CAMS_DEMO if mode==DEMO_MODE else MARINE_DEMO
        m=manifest(demo)
        if m.get("kind")!="synthetic":raise ValueError("Expected isolated synthetic demo store")
        return str(demo),m,False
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
    if m["kind"]=="synthetic":
        st.warning("SYNTHETIC REGRESSION DEMO — mathematical test pattern, not provider model output or observations.")
        st.caption(f"Fixture UTC: {m['valid_time']} | grid {m['grid_resolution_deg']}°")
        return
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(m["valid_time"].replace("Z","+00:00"))).total_seconds()/3600
    daily=m.get("time_semantics")=="daily_mean"
    st.caption(f"{m['source']} • run {m.get('run_time') or 'not reported'} • valid {m['valid_time']} • {m['grid_resolution_deg']}° display grid"+(" • daily mean" if daily else ""))
    if age>(48 if daily else 12):st.warning(f"Historical/stale for a live view: model valid time is {age:.1f} hours old.")
    if age<0:st.info("Forecast valid time is in the future.")
def page(layer=None,title=None,choices=None,default_view="Map"):
    # Reject an inconsistent mixed-version registry before looking up a title.
    required=([layer] if layer is not None else [])+list(choices or [])
    missing=[k for k in required if k not in FIELDS or k not in VISIBLE]
    if missing:
        st.title(title or "Scientific layer not registered")
        st.error("Missing layer definitions or color scales: "+", ".join(missing)+
                 ". Install matching live_engine/_core/grid.py, render.py and catalogue modules.")
        return
    st.title(title or (FIELDS[layer][1] if layer else "Global Earth live explorer"))
    is_composition=layer in COMPOSITION_FIELDS or (choices is not None and all(k in COMPOSITION_FIELDS for k in choices))
    is_ocean=layer in OCEAN_FIELDS or (choices is not None and all(k in OCEAN_FIELDS for k in choices))
    mode=mode_selector(include_demo=is_composition or (layer is None and choices is None),latest_first=is_composition or is_ocean,include_marine=is_ocean or (layer is None and choices is None))
    st.caption("Model-based scientific fields, not real-time sensor measurements. No WebGL required.")
    auto=st.checkbox("Reload published data every five minutes")
    @st.fragment(run_every=300 if auto else None)
    def content():
        if st.button("Reload data"):remote_man.clear()
        if mode.startswith("Bundled"):st.warning("Historical NOAA example: 14 December 2026, 00 UTC. Not current conditions.")
        try:
            root,m,remote=source(mode)
            available=set(m["layers"])
            opts=choices or (list(COMPOSITION_FIELDS) if mode==DEMO_MODE else list(OCEAN_FIELDS) if mode==MARINE_DEMO_MODE else list(VISIBLE))
            key=layer or st.selectbox("Scientific layer",opts,format_func=lambda k:FIELDS[k][1])
            if key not in available:
                st.warning("No validated provider grid for this layer in the selected store.")
                if key in COMPOSITION_FIELDS:st.info("Acquire all seven CAMS fields with fetch-cams-composition or import-cams-composition. Select the explicit synthetic demo to inspect the interface without credentials.")
                elif key in OCEAN_FIELDS:st.info("Run fetch-marine or import-marine for all four provider datasets. Select the explicit synthetic ocean demo to inspect without credentials.")
                else:st.info("Run the acquisition scheduler and select latest published fields.")
                return
            get=lambda k:checked_field(root,k,m,remote)
            s=get(key);info(s)
            vals=s.values[np.isfinite(s.values)]
            a,b,c=st.columns(3);a.metric("Units",s.meta["units"]);b.metric("Valid grid cells",f"{len(vals):,}");c.metric("Grid maximum",f"{vals.max():.2f}")
            if st.radio("View",["Map","Animated globe"],index=1 if default_view=="Animated globe" else 0,horizontal=True)=="Map":
                st.plotly_chart(display_map(s),use_container_width=True)
            else:
                pair={"wind":("u10","v10"),"ocean_speed":("ocean_u","ocean_v")}.get(key,())
                subset={k:get(k) for k in available} if layer is None and choices is None else {key:s,**{k:get(k) for k in pair if k in available}}
                embed(subset,key)
            if key in COMPOSITION_FIELDS or key in OCEAN_FIELDS:
                st.caption(description(key) if key in COMPOSITION_FIELDS else ocean_interpretation(key))
                if key in OCEAN_FIELDS and s.meta.get("actual_depth_m") is not None:st.caption(f"Actual native model depth: {s.meta['actual_depth_m']:.3f} m (target {s.meta['depth_target_m']:g} m)")
                if s.meta.get("attribution"):st.caption(s.meta["attribution"])
                with st.expander("Sample a grid point"):
                    lat=st.number_input("Latitude (degrees)",min_value=-90.0,max_value=90.0,value=0.0,step=.5)
                    lon=st.number_input("Longitude (degrees)",min_value=-180.0,max_value=180.0,value=0.0,step=.5)
                    val=float(sample(s,lon,lat,method="nearest"))
                    st.write(f"Nearest display cell: {val:.4g} {s.meta['units']}" if np.isfinite(val) else "Cell unavailable (masked)")
                    st.caption("Nearest display cell, not a ground sensor or local exposure estimate.")
            if key=="rainfall":st.caption("Instantaneous model precipitation rate, not daily accumulated rainfall.")
            if key=="wave":st.caption("Significant wave height—not maximum single-wave height.")
            pair={"wind":("u10","v10"),"ocean_speed":("ocean_u","ocean_v")}.get(key,("",""))
            u=get(pair[0]) if pair[0] in available else None
            v=get(pair[1]) if pair[1] in available else None
            st.download_button("Download synthetic demo KMZ" if s.meta["kind"]=="synthetic" else "Download Google Earth KMZ",kmz_bytes(s,u,v),("demo_" if s.meta["kind"]=="synthetic" else "")+key+".kmz")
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

def cams_status_page():
    st.title("CAMS atmospheric composition status")
    mode=mode_selector(include_demo=True,latest_first=True)
    if mode==DEMO_MODE:st.warning("SYNTHETIC REGRESSION DEMO — no real CAMS data.")
    try:
        root,m,remote=source(mode);state=composition_status(m)
        st.metric("Available CAMS layers",f"{len(state['available'])}/7")
        st.write("Complete and provenance/time-coherent transaction" if state["coherent"] else "Incomplete or mixed-cycle/batch CAMS fields")
        rows=[]
        for k,s in SPECIES.items():
            item=m["layers"].get(k);meta=item["meta"] if item else {}
            rows.append({"Field":s.label,"Unit":s.units,"Parameter ID":s.param_id,"Status":"Available" if item else "Unavailable","Run UTC":meta.get("run_time"),"Valid UTC":meta.get("valid_time"),"Kind":meta.get("kind")})
        st.dataframe(rows,hide_index=True,use_container_width=True)
        st.caption("Status describes manifest entries. Grid files are checksum-validated when opened.")
        if not state["coherent"]:st.info("Run the authorized CAMS seven-field fetch or import command; no substitute data is used.")
        st.markdown("[CAMS ADS dataset](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts) · [API setup](https://ads.atmosphere.copernicus.eu/how-to-api)")
    except Exception as e:st.error(f"Could not read composition status: {e}")

def marine_profile_page(group):
    import plotly.graph_objects as go
    keys=TEMPERATURE_FIELDS if group=="temperature" else SALINITY_FIELDS
    st.title("Ocean "+group+" versus depth")
    mode=mode_selector(latest_first=True,include_marine=True)
    st.caption("Five nearest available model levels; no interpolation through missing water or across depth.")
    try:
        root,m,remote=source(mode)
        if not all(k in m["layers"] for k in keys):
            st.warning("Complete profile unavailable. Acquire real Marine products or select the explicit synthetic demo.");return
        fields=[checked_field(root,k,m,remote) for k in keys]
        info(fields[0])
        if len({s.meta.get("marine_batch_id") for s in fields})!=1 or not fields[0].meta.get("marine_batch_id"):raise ValueError("Mixed profile batch")
        lat=st.number_input("Latitude",min_value=-90.0,max_value=90.0,value=0.0,step=.5)
        lon=st.number_input("Longitude",min_value=-180.0,max_value=180.0,value=0.0,step=.5)
        depths=[s.meta["actual_depth_m"] for s in fields]
        values=[float(sample(s,lon,lat,method="nearest")) for s in fields]
        unit=fields[0].meta["units"]
        fig=go.Figure(go.Scatter(x=[v if np.isfinite(v) else None for v in values],y=depths,mode="lines+markers",connectgaps=False))
        fig.update_layout(xaxis_title=unit,yaxis_title="Model depth (m)",yaxis_autorange="reversed",height=420)
        st.plotly_chart(fig,use_container_width=True)
        st.dataframe([{"Requested depth (m)":s.meta["depth_target_m"],"Actual depth (m)":d,"Value":v if np.isfinite(v) else None,"Unit":unit} for s,d,v in zip(fields,depths,values)],hide_index=True,use_container_width=True)
        if not np.isfinite(values).any():st.info("All selected depths masked at this point.")
        selected=st.selectbox("Depth map",keys,format_func=lambda k:OCEAN_CATALOG[k].label)
        s=fields[keys.index(selected)]
        st.plotly_chart(display_map(s),use_container_width=True)
        st.download_button("Download depth KMZ",kmz_bytes(s),("demo_" if s.meta["kind"]=="synthetic" else "")+selected+".kmz")
        if s.meta.get("attribution"):st.caption(s.meta["attribution"])
    except Exception as e:st.error(f"Profile unavailable: {e}")

def marine_status_page():
    st.title("Copernicus Marine data status")
    mode=mode_selector(latest_first=True,include_marine=True)
    if mode==MARINE_DEMO_MODE:st.warning("SYNTHETIC OCEAN REGRESSION DEMO — no real provider data.")
    try:
        root,m,remote=source(mode);state=marine_status(m)
        st.metric("Available ocean grids",f"{len(state['available'])}/{len(OCEAN_FIELDS)}")
        st.write("Complete daily batch" if state["coherent"] else "Incomplete or mixed daily batch")
        rows=[]
        for k,s in OCEAN_CATALOG.items():
            meta=m["layers"].get(k,{}).get("meta",{})
            rows.append({"Layer":s.label,"Units":s.unit,"Status":"Available" if meta else "Unavailable","UTC":meta.get("valid_time"),"Actual depth (m)":meta.get("actual_depth_m"),"Kind":meta.get("kind")})
        st.dataframe(rows,hide_index=True,use_container_width=True)
        st.caption("Manifest-level status; each loaded snapshot is checksum-validated. Daily mean timestamp is not necessarily forecast cycle time.")
        st.markdown("[Global Ocean Physics product](https://data.marine.copernicus.eu/product/GLOBAL_ANALYSISFORECAST_PHY_001_024/description)")
    except Exception as e:st.error(str(e))

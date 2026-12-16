"""Streamlit view, reusable by existing numbered-page router or standalone app."""
from pathlib import Path
from datetime import datetime,timezone
import base64,json,os
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from .grid import FIELDS,sha256
from .store import manifest,read_field
from .demo import demo
from .remote import read_manifest,read_remote_field
from .render import SCALES,VISIBLE,rgba,png,coastline,kmz_bytes,network_link

ROOT=Path(__file__).resolve().parents[1]
def store_root():return Path(os.environ.get("LIVE_B_DATA",str(ROOT/"data/model")))

def display_map(s):
    lo,hi,pal=SCALES[s.field]
    step=max(1,int(np.ceil(np.sqrt(s.values.size/130_000))))
    fig=go.Figure(go.Heatmap(
      x=s.lon[::step],y=s.lat[::step],z=s.values[::step,::step],
      zmin=lo,zmax=hi,colorscale=[[i/(len(pal)-1),c] for i,c in enumerate(pal)],
      colorbar={"title":s.meta["units"],"thickness":16},
      hovertemplate="Lon %{x:.2f}° | Lat %{y:.2f}°<br>%{z:.2f} "+s.meta["units"]+"<extra></extra>",
      connectgaps=False,hoverongaps=False))
    xs=[];ys=[]
    for line in coastline():
        prev=None
        for x,y,*_ in line:
            if prev is not None and abs(x-prev)>180:xs.append(None);ys.append(None)
            xs.append(x);ys.append(y);prev=x
        xs.append(None);ys.append(None)
    if xs:
        fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line={"color":"#c2d5de","width":0.7},hoverinfo="skip",showlegend=False))
    fig.update_layout(height=520,margin={"l":28,"r":28,"t":12,"b":34},paper_bgcolor="#101b2d",
      plot_bgcolor="#101b2d",font={"color":"#dfebf2"},dragmode="zoom",
      xaxis={"range":[-180,180],"title":"Longitude (°E)","dtick":60,"gridcolor":"#263a4b"},
      yaxis={"range":[-90,90],"title":"Latitude (°N)","dtick":30,"scaleanchor":"x","scaleratio":1,"gridcolor":"#263a4b"})
    return fig

def canvas_payload(u,v,s):
    # Use 1–2° subsampled vectors for browser payload, not bulk source download.
    step=max(1,round(1/u.meta["grid_resolution_deg"]))
    # Preserve canonical equal-spaced periodic longitude by selecting a divisor.
    while len(u.lon)%step:step-=1
    def arr(a):return [[float(z) if np.isfinite(z) else None for z in row] for row in a[::step,::step]]
    payload={"lon":u.lon[::step].tolist(),"lat":u.lat[::step].tolist(),"u":arr(u.values),"v":arr(v.values),
             "image":"data:image/png;base64,"+base64.b64encode(png(rgba(s))).decode()}
    return json.dumps(payload,allow_nan=False).replace("<","\\u003c")

@st.cache_data(max_entries=24,show_spinner=False)
def cached_field(root,key,man):
    return read_field(root,key,man)

@st.cache_data(ttl=300,max_entries=4,show_spinner=False)
def remote_manifest(url):return read_manifest(url)

@st.cache_data(max_entries=24,show_spinner=False)
def cached_remote(url,key,man):return read_remote_field(url,key,man)

def show():
    st.title("Global scientific grids")
    st.caption("LIVE-V1.0B · numerical model snapshots and transparent provenance")
    mode=st.radio("Data source",["Provider snapshots","Bundled NOAA historical sample","Synthetic test fixtures"],horizontal=True)
    st.caption("The model store is updated by the acquisition CLI or a separate scheduler. Refresh reloads published results, not a new network request.")
    auto=st.checkbox("Reload published snapshots every 5 minutes",value=False)
    @st.fragment(run_every=300 if auto else None)
    def panel():
        if st.button("Reload snapshots"):remote_manifest.clear()
        try:
            if mode.startswith("Synthetic"):
                fields=demo(2.0);m=None;root=None
                st.warning("SYNTHETIC TEST FIXTURES — not real weather or air quality.")
                get=lambda k:fields[k];available=set(fields)
            else:
                remote_url=os.environ.get("LIVE_B_MANIFEST_URL","")
                if not remote_url:
                    try:remote_url=st.secrets.get("LIVE_B_MANIFEST_URL","")
                    except (FileNotFoundError,KeyError):pass
                is_remote=bool(remote_url) and mode=="Provider snapshots"
                root=(ROOT/"examples/provider_snapshot") if mode.startswith("Bundled") else store_root()
                m=remote_manifest(remote_url) if is_remote else manifest(root)
                available=set(m["layers"])
                if mode.startswith("Bundled"):st.warning("HISTORICAL NOAA SAMPLE — December 14, 2026 00 UTC; not current conditions.")
                if m.get("kind") not in (None,"model"):raise ValueError("Provider mode requires a model-only store")
                if not available:
                    st.info("No provider snapshot yet. Run fetch-noaa or import an authorized CAMS file.")
                    return
                get=(lambda k:cached_remote(remote_url,k,m)) if is_remote else (lambda k:cached_field(str(root),k,m))
            layer=st.selectbox("Scientific layer",list(VISIBLE),format_func=lambda k:FIELDS[k][1])
            if layer not in available:
                st.warning("This layer is unavailable in the selected data store. No synthetic substitution.")
                st.markdown("[CAMS global forecasts](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts)")
                return
            s=get(layer)
            st.subheader(FIELDS[layer][1])
            if s.meta["kind"]=="model":
                stamp=datetime.fromisoformat(s.meta["valid_time"].replace("Z","+00:00"))
                age=(datetime.now(timezone.utc)-stamp).total_seconds()/3600
                st.info(f"MODEL SNAPSHOT · valid {s.meta['valid_time']} · run {s.meta['run_time']} · age {age:.1f} h (negative = forecast)")
                if age>12:st.warning("Older than 12 hours: historical/stale for a live view.")
            finite=s.values[np.isfinite(s.values)]
            a,b,c,d=st.columns(4)
            a.metric("Units",s.meta["units"]);b.metric("Grid",f"{s.meta['grid_resolution_deg']}°")
            c.metric("Finite cells",f"{len(finite):,}");d.metric("Grid maximum",f"{finite.max():.2f}")
            st.plotly_chart(display_map(s),use_container_width=True)
            st.caption("Fixed engineering color range, clipped at legend limits. Blank cells = missing. Equirectangular projection, no WebGL required.")
            u=v=None
            if layer=="wind" and {"u10","v10"}<=available:
                u,v=get("u10"),get("v10")
                if st.checkbox("Animate wind direction (Canvas 2D)",value=False):
                    import streamlit.components.v1 as components
                    t=(Path(__file__).parent/"assets/wind.html").read_text()
                    components.html(t.replace("__PAYLOAD__",canvas_payload(u,v,s)),height=455)
            if layer.startswith("pm"):st.caption("Modeled ambient mass concentration; not a sensor measurement, personal exposure estimate or AQI.")
            if layer=="wave":st.caption("Significant wave height, not a maximum individual wave. Not a marine navigation warning.")
            st.download_button("Download Google Earth KMZ",kmz_bytes(s,u,v),f"{layer}.kmz",mime="application/vnd.google-earth.kmz")
            with st.expander("Data provenance and quality"):
                st.json(s.meta)
                st.write(f"Masked cells: {s.values.size-len(finite):,} / {s.values.size:,}")
                st.caption("Coastlines: Natural Earth, public-domain cartographic data; not a navigation chart.")
        except (OSError,ValueError,KeyError,TypeError) as e:
            st.error(f"Validated snapshot unavailable: {e}")
    panel()
    with st.expander("Google Earth Pro auto-refresh"):
        url=st.text_input("Public HTTPS URL to a published .kmz or .kml")
        if url:
            try:st.download_button("Download NetworkLink KML",network_link(url),"live_networklink.kml")
            except ValueError as e:st.error(str(e))
        st.caption("Open in Google Earth Pro. A separate publisher must update that HTTPS file. No website is hosted by Google Earth Pro.")

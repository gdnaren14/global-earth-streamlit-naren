"""No-WebGL monsoon context browser. Reads only already-published provider fields."""
import json,os
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from . import monsoon_monitor as M
from ._core.render import SCALES,coastline
from .frontend_payload import build
from ._core.grid import FIELDS

@st.cache_data(ttl=300,max_entries=5,show_spinner=False)
def cached(source,remote):return M.load_fields(source,remote=remote)

def hosted_url():
    value=os.environ.get("LIVE_MANIFEST_URL","")
    if not value:
        try:value=st.secrets.get("LIVE_MANIFEST_URL","")
        except (FileNotFoundError,KeyError):pass
    return value

def combined_map(f,region,scalar):
    s=f[scalar];iy,ix,bounds=M.region_slice(s,region);w,so,e,n=bounds
    stride=max(1,int(np.ceil(np.sqrt(len(iy)*len(ix)/100000))))
    lo,hi,palette=SCALES[scalar]
    fig=go.Figure(go.Heatmap(x=s.lon[ix[::stride]],y=s.lat[iy[::stride]],z=s.values[np.ix_(iy[::stride],ix[::stride])],
        zmin=lo,zmax=hi,colorscale=[[i/(len(palette)-1),c] for i,c in enumerate(palette)],
        colorbar={"title":s.meta["units"],"thickness":14},connectgaps=False,hoverongaps=False,
        hovertemplate="Lon %{x:.2f}° / Lat %{y:.2f}°<br>%{z:.2f} "+s.meta["units"]+"<extra></extra>"))
    cx=[];cy=[]
    for line in coastline():
        prev=None
        for x,y,*_ in line:
            if prev is not None and abs(x-prev)>180:cx.append(None);cy.append(None)
            cx.append(x);cy.append(y);prev=x
        cx.append(None);cy.append(None)
    if cx:fig.add_trace(go.Scatter(x=cx,y=cy,mode="lines",line={"color":"#aec7d0","width":.75},hoverinfo="skip",showlegend=False))
    vx=[];vy=[]
    for glyph in M.vector_glyphs(f,region):
        for line in glyph:
            vx.extend([line[0][0],line[1][0],None]);vy.extend([line[0][1],line[1][1],None])
    if vx:fig.add_trace(go.Scatter(x=vx,y=vy,mode="lines",line={"color":"#f2f7f4","width":1.1},hoverinfo="skip",showlegend=False))
    if region==M.GLOBAL:
        for key,r in M.REGIONS.items():
            x0,y0,x1,y1=r.box
            fig.add_shape(type="rect",x0=x0,x1=x1,y0=y0,y1=y1,line={"color":"#ffd29b","width":1.1})
    fig.update_layout(height=555,paper_bgcolor="#0f2130",plot_bgcolor="#0f2130",font={"color":"#d8e9f1"},
        margin={"t":15,"b":40,"l":30,"r":24},xaxis={"title":"Longitude (°E)","range":[w,e]},
        yaxis={"title":"Latitude (°N)","range":[so,n],"scaleanchor":"x","scaleratio":1},dragmode="zoom")
    return fig

def globe(f,scalar,center,projection):
    root=M.ROOT/"frontend"
    html=(root/"monsoon_circulation.html").read_text(encoding="utf-8")
    data=json.dumps(build(f),allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    html=html.replace("__PAYLOAD__",data).replace("__SCALAR__",json.dumps(scalar)).replace("__CENTER__",str(int(center))).replace("__PROJECTION__",json.dumps(projection))
    for name in ("projection","scalar_overlay","wind_particles"):
        html=html.replace('<script src="'+name+'.js"></script>',"<script>"+(root/(name+".js")).read_text(encoding="utf-8")+"</script>")
    components.html(html,height=610,scrolling=True)

def page():
    st.title("Global monsoon monitor")
    st.caption("NOAA GFS · 10 m modeled wind + rain rate + mean sea-level pressure")
    mode=st.radio("Data source",["Latest published provider fields","Historical NOAA example (14 Dec 2026)"],horizontal=True)
    hist=mode.startswith("Historical")
    url="" if hist else hosted_url()
    source=url or str(M.HIST if hist else M.LATEST)
    if st.button("Reload validated data"):cached.clear()
    auto=st.checkbox("Reload published archive every five minutes while page stays open",disabled=hist)
    @st.fragment(run_every=300 if auto and not hist else None)
    def content():
        try:f=cached(source,bool(url))
        except (OSError,ValueError,KeyError):
            st.warning("No coherent model archive. Update NOAA fields or select the explicitly historical archive; no synthetic or silent fallback.")
            st.stop()
        m=f["wind"].meta;age=M.age_hours(f)
        if hist:st.warning("HISTORICAL NOAA MODEL — not current weather.")
        elif age>12:st.warning(f"Stale model valid time ({age:.1f} hours old).")
        elif age<0:st.info("Forecast model valid time is in the future.")
        st.write(f"**{m['source']}** · Model run {m['run_time']} · Valid {m['valid_time']} (UTC)")
        st.caption("This is a monsoon context explorer, not a monsoon onset, active/break or flood-warning classifier.")
        region=st.selectbox("Region",[M.GLOBAL,*M.REGIONS],format_func=lambda x:"Global overview" if x==M.GLOBAL else M.REGIONS[x].label)
        label=M.REGIONS[region].label if region!=M.GLOBAL else "Global view"
        if region!=M.GLOBAL:
            st.info(M.REGIONS[region].season+" · "+M.season_context(region,int(m["valid_time"][5:7]))+". Calendar context only.")
        stats=M.region_stats(f,region)
        def fmt(key,units):return "Unavailable" if stats[key] is None else f"{stats[key]:.2f} {units}"
        a,b,c=st.columns(3)
        a.metric("Area-weighted rain rate",fmt("mean_rain_mm_h","mm/h"))
        b.metric("Area-weighted wind speed",fmt("mean_wind_m_s","m/s"))
        c.metric("Mean sea-level pressure",fmt("mean_mslp_hpa","hPa"))
        st.caption(f"Region: {label} · Joint valid area: {stats['coverage_pct']:.1f}% · {m['grid_resolution_deg']}° display grid · land and sea jointly")
        scalar=st.selectbox("Colour overlay",M.SCALARS,format_func=lambda x:FIELDS[x][1])
        view=st.radio("View",["Regional map and flow vectors","Global animated particles"],horizontal=True)
        if view.startswith("Regional"):
            st.plotly_chart(combined_map(f,region,scalar),use_container_width=True)
        else:
            center=st.slider("Central longitude (°E)",-180,180,80,5)
            projection=st.radio("Projection",["Orthographic globe","World map"],horizontal=True)
            globe(f,scalar,center,"globe" if projection.startswith("Orthographic") else "map")
            st.caption("Animation is global regardless of regional stats selection. Browser grid is thinned; particles illustrate a frozen 10 m wind field.")
        st.caption("Rain rate is instantaneous, not accumulated rainfall. Arrows point along the flow, not actual air-parcel trajectories. Map windows are illustrative, may overlap and are not official monsoon domains.")
        with st.expander("Region diagnostics",expanded=True):
            st.json(stats)
            st.caption("Rain-rate area ≥1 mm/h is an illustrative diagnostic, not a hazard threshold. Mean vector FROM is omitted for a near-zero resultant.")
        st.subheader("Annual monsoon context")
        month=int(m["valid_time"][5:7])
        st.dataframe([{"Region":r.label,"Season":r.season,"Snapshot-month context":M.season_context(k,month),"Mean rain (mm/h)":M.region_stats(f,k)["mean_rain_mm_h"],
                    "Mean wind (m/s)":M.region_stats(f,k)["mean_wind_m_s"]} for k,r in M.REGIONS.items()],hide_index=True,use_container_width=True)
        st.download_button("Google Earth Pro regional KMZ",M.kmz(f,region,scalar),f"{'historical_' if hist or age>12 else 'model_'}monsoon_{region}_{scalar}.kmz","application/vnd.google-earth.kmz")
        with st.expander("Provider metadata"):
            st.json({k:v.meta for k,v in f.items() if k in ("u10","v10","rainfall","pressure")})
    content()

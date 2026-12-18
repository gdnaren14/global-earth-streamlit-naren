"""Streamlit page; Canvas 2D globe, Plotly SVG ground track, validated downloads."""
from datetime import datetime, timezone
from pathlib import Path
import json
import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
import pandas as pd
from . import satellite_live_catalog as cat
from . import satellite_live_orbit as orb
from .satellite_live_export import kml, kmz

ROOT=Path(__file__).resolve().parents[1]

@st.cache_data
def coastlines():
    path=ROOT/"frontend"/"satellite_coastline.geojson"
    if not path.exists():return []
    try:
        result=[]
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            g=f["geometry"]
            if g["type"]=="LineString":result.append(g["coordinates"])
            elif g["type"]=="MultiLineString":result.extend(g["coordinates"])
        return result
    except (ValueError,KeyError,OSError):return []

def render_track(result):
    points=result["points"];coast=coastlines()
    p=points[0]
    cols=st.columns(4)
    cols[0].metric("Latitude",f"{p['lat']:.3f}°");cols[1].metric("Longitude",f"{p['lon']:.3f}°")
    cols[2].metric("Altitude",f"{p['alt_km']:.1f} km");cols[3].metric("Approx. period",f"{result['period_min']:.1f} min")
    st.caption("First predicted point • "+p["utc"]+" • "+result["kind"])
    st.caption("Element epoch: "+result["epoch"]+" | Source: "+result["source"])
    template=(ROOT/"frontend"/"satellite_orbit_globe.html").read_text(encoding="utf-8")
    data=json.dumps({**result,"coastline":coast},allow_nan=False).replace("<","\\u003c")
    components.html(template.replace("__ORBIT_PAYLOAD__",data),height=785,scrolling=True)
    with st.expander("2D world ground track",expanded=True):
        fig=go.Figure()
        xx=[];yy=[]
        for line in coast:
            xx.extend([*([p[0] for p in line]),None]);yy.extend([*([p[1] for p in line]),None])
        if xx:fig.add_trace(go.Scatter(x=xx,y=yy,mode="lines",line=dict(color="#9aafbd",width=1),name="Coastline",hoverinfo="skip"))
        for i,track in enumerate(orb.segments(points)):
            fig.add_trace(go.Scatter(x=[p["lon"] for p in track],y=[p["lat"] for p in track],mode="lines+markers",marker=dict(size=3),line=dict(color="#26a69a",width=2),name="Ground track",showlegend=(i==0),text=[p["utc"] for p in track],hovertemplate="%{text}<br>Lon %{x:.2f}°<br>Lat %{y:.2f}°<extra></extra>"))
        fig.update_xaxes(title="Longitude (°)",range=[-180,180],dtick=60)
        fig.update_yaxes(title="Latitude (°)",range=[-90,90],dtick=30,scaleanchor="x",scaleratio=1)
        fig.update_layout(height=430,margin=dict(l=10,r=10,t=20,b=10),showlegend=False)
        st.plotly_chart(fig,use_container_width=True)
    frame=pd.DataFrame([{k:v for k,v in p.items() if k!="xyz"} for p in points])
    with st.expander("Predicted coordinates and downloads",expanded=True):
        st.dataframe(frame,use_container_width=True,hide_index=True)
        name=f"orbit_{result['catalog_number']}"
        a,b,c=st.columns(3)
        a.download_button("Google Earth KMZ",kmz(result),f"{name}.kmz","application/vnd.google-earth.kmz")
        b.download_button("KML track",kml(result),f"{name}.kml","application/vnd.google-earth.kml+xml")
        c.download_button("Coordinates CSV",frame.to_csv(index=False).encode(),f"{name}.csv","text/csv")

def options(obj,ts,source,kind,default_start,provider=False):
    if provider:
        now=st.checkbox("Start at current UTC on rerun",value=True,key="orbit_current")
    else:now=False
    if now:start=datetime.now(timezone.utc).isoformat()
    else:start=st.text_input("Track start (ISO UTC)",value=default_start,key="start_"+kind)
    duration=st.slider("Track duration (minutes)",5,1440,100 if obj.model.no_kozai>0.025 else 720,5,key="mins_"+kind)
    step=st.selectbox("Sampling interval (seconds)",[60,120,300,600],index=1,key="step_"+kind)
    try:
        age=abs((cat.utc(start)-obj.epoch.utc_datetime()).total_seconds())/86400
        st.caption(f"Track start is {age:.2f} days from element epoch. Propagation limited to ±7 days; precision degrades away from epoch.")
        if age>2:st.warning("Elements are distant from the requested time. Refresh or choose a nearer time; do not use predictions operationally.")
        with st.spinner("Computing SGP4 track…"):
            result=orb.propagate(obj,ts,start,int(duration),int(step),source,kind)
        render_track(result)
    except (ValueError,RuntimeError,OverflowError,OSError) as e:st.error(str(e))

def select_record(rows,key):
    ids={int(r["NORAD_CAT_ID"]):r for r in rows}
    if not ids:st.warning("No matching orbital records in this catalogue.");return None
    selection=st.selectbox("Satellite",list(ids),format_func=lambda n:f"{ids[n]['OBJECT_NAME']} • NORAD {n}",key=key)
    return ids[selection]

def orbit_page():
    st.title("Satellite orbit explorer")
    st.caption("LIVE 1.7.1 · SGP4 predictions from published orbital elements; not live telemetry or a navigation service.")
    mode=st.radio("Orbital elements",["Historical ISS sample (offline)","Updated provider catalogue","My GP CSV / TLE"],key="orbit_mode")
    if mode=="Historical ISS sample (offline)":
        st.info("Historical ISS example from January 2014 — not today's ISS position.")
        options(*orb.from_tle(orb.SAMPLE_LINE1,orb.SAMPLE_LINE2,orb.SAMPLE_NAME),orb.SAMPLE_SOURCE,"historical_sample",orb.SAMPLE_TIME)
    elif mode=="Updated provider catalogue":
        group=st.selectbox("Catalogue",list(cat.GROUPS),format_func=cat.GROUPS.get)
        auto=st.checkbox("Refresh selected catalogue every two hours while this page remains open",value=False)
        st.caption("Provider: CelesTrak. One request per group per 2 hours at most; any failure pauses network requests. Cache is local to this deployment.")
        @st.fragment(run_every=7200 if auto else None)
        def provider_view():
            root=cat.cache_dir()
            fetch=st.button("Fetch / reuse verified catalogue",key="fetch_"+group)
            if fetch or auto:
                try:st.success(cat.refresh(root,group)["refresh_status"])
                except Exception as e:st.error(str(e))
            try:
                status=cat.state(root)
                if status["stopped"]:st.warning("Provider paused; administrator must investigate before resuming via CLI.")
                doc=cat.read_cache(root,group)
            except (FileNotFoundError,ValueError,OSError,KeyError) as e:
                st.info("No validated archive available. Use Fetch or switch to the historical or manual input.");return
            st.caption("Retrieved UTC: "+doc["retrieved_utc"]+" | Archive SHA-256: "+doc["sha256"][:16]+"…")
            rows=cat.navic(doc["rows"]) if group=="gnss" else doc["rows"]
            r=select_record(rows,"record_"+group)
            if r:
                try:
                    obj,ts=orb.from_omm(r)
                    options(obj,ts,doc["source_url"],"provider_model",datetime.now(timezone.utc).isoformat(),True)
                except (ValueError,RuntimeError,OverflowError) as e:st.error(str(e))
        provider_view()
    else:
        fmt=st.radio("Input format",["GP CSV","TLE"])
        try:
            if fmt=="GP CSV":
                file=st.file_uploader("GP CSV file",type=["csv"])
                if not file:return
                row=select_record(cat.parse_csv(file.getvalue()),"manual_record")
                if not row:return
                obj,ts=orb.from_omm(row)
            else:
                name=st.text_input("Name",value="User satellite",max_chars=100)
                l1=st.text_input("TLE line 1",max_chars=69)
                l2=st.text_input("TLE line 2",max_chars=69)
                if not (l1 and l2):return
                obj,ts=orb.from_tle(l1,l2,name)
            options(obj,ts,"User supplied — provenance not independently verified","user_elements",obj.epoch.utc_datetime().isoformat())
        except (ValueError,RuntimeError,OverflowError) as e:st.error(str(e))

"""Offline-first Streamlit satellite browser, no Cesium/WebGL dependency."""
from pathlib import Path
import io,json,os
import streamlit as st
from PIL import Image
from .satellite_catalog import PRODUCTS,WORLDVIEW,DOCS
from .satellite_store import index,get
from .satellite_render import globe
from .satellite_kml import kmz
from .satellite_remote import read_index,read_image
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"data/satellite"
def hosted_url():
    url=os.environ.get('SATELLITE_INDEX_URL','')
    if not url:
        try:url=st.secrets.get('SATELLITE_INDEX_URL','')
        except (FileNotFoundError,KeyError):pass
    return url
@st.cache_data(ttl=300,max_entries=4,show_spinner=False)
def hosted_index(url):return read_index(url)
@st.cache_data(ttl=300,max_entries=8,show_spinner=False)
def hosted_raster(url,idx,key,stamp):return read_image(url,idx,key,stamp)
def archives():
    return {"Local refreshed archive":BASE/"live","Bundled provider archive":BASE/"archived"}
def page(title,key=None):
    st.title(title)
    st.caption("Imagery: NASA Global Imagery Browse Services (GIBS), part of NASA ESDIS.")
    st.caption("NASA GIBS rendered imagery · historical dates are explicitly marked · not numerical measurements")
    selected=st.selectbox("Satellite product",list(PRODUCTS),format_func=lambda k:PRODUCTS[k].title,index=list(PRODUCTS).index(key) if key else 0)
    product=PRODUCTS[selected]
    st.write(product.limitation)
    sources=archives()
    options=[name for name,path in sources.items() if index(path)["products"].get(selected)]
    url=hosted_url()
    if url:options.insert(0,"Hosted provider archive")
    if not options:
        st.warning("No verified image for this layer in local or bundled archives. Use the refresh command; no generated image substitutes for provider data.")
        st.code(f"python -m live_engine.satellite_cli refresh --layer {selected}",language="bash")
        st.markdown(f"[NASA Worldview]({WORLDVIEW}) · [GIBS documentation]({DOCS})")
        return
    name=st.radio("Image archive",options)
    try:
        remote=name=="Hosted provider archive"
        idx=hosted_index(url) if remote else index(sources[name])
        dates=sorted(idx["products"].get(selected,{}),reverse=True)
        if not dates:
            st.warning("Selected archive does not contain this product.");return
        stamp=st.selectbox("Requested UTC date/time",dates)
        raw,meta=hosted_raster(url,idx,selected,stamp) if remote else get(sources[name],selected,stamp)
    except Exception as exc:
        st.warning(f"Image validation failed: {exc}");return
    st.info(f"{name} — {stamp} — time status: {meta['time_status']}. Availability does not guarantee complete coverage.")
    if meta["opaque_or_partial_alpha_fraction"]==0:st.warning("No visible pixels returned. This does not prove no fires were present.")
    st.caption("Image alpha fraction: {:.1%}; not a scientific retrieval-coverage metric. Opaque fill can still represent no data.".format(meta["opaque_or_partial_alpha_fraction"]))
    mode=st.radio("Projection",["Geographic map","CPU-rendered globe"],horizontal=True)
    if mode=="Geographic map":
        canvas=Image.open(io.BytesIO(raw)).convert("RGBA")
        base=Image.new("RGBA",canvas.size,(22,34,48,255));base.alpha_composite(canvas)
        st.image(base,use_container_width=True,caption="EPSG:4326; north up; longitude −180° to +180°")
    else:
        left,right=st.columns(2)
        lon=left.slider("Central longitude",-180,180,140 if selected=="cyclone" else -75 if selected=="infrared" else 0,5)
        lat=right.slider("Central latitude",-90,90,0,5)
        st.image(globe(raw,meta,lon,lat),caption="Orthographic view • transparent pixels shown on neutral globe")
    opacity=st.slider("Google Earth overlay opacity (%)",0,100,85)
    st.download_button("Export Google Earth Pro KMZ",kmz(raw,meta,opacity),file_name=f"{selected}_{stamp.replace(':','')}.kmz",mime="application/vnd.google-earth.kmz")
    st.download_button("Download original provider PNG",raw,file_name=f"{selected}.png",mime="image/png")
    with st.expander("Image provenance"):
        st.json(meta)
        from urllib.parse import urlencode
        link=WORLDVIEW+"?"+urlencode({"l":product.layer,"t":stamp})
        st.markdown(f"[GIBS API]({DOCS}) · [Open layer/date in NASA Worldview]({link})")
def status_page():
    st.title("Satellite data status")
    for name,path in archives().items():
        st.subheader(name)
        obj=index(path)
        reports=json.loads((path/"last_refresh.json").read_text()) if (path/"last_refresh.json").exists() else {}
        rows=[]
        for key,p in PRODUCTS.items():
            dates=obj["products"].get(key,{})
            stamp=max(dates) if dates else None
            rows.append({"Product":p.title,"Archive date":stamp or "Unavailable","Time status":dates[stamp]["meta"]["time_status"] if stamp else "—","Last refresh":reports.get(key,{}).get("status","Not attempted")})
        st.dataframe(rows,use_container_width=True,hide_index=True)
        if reports:
            with st.expander("Recent acquisition details"):st.json(reports)
    st.code("python -m live_engine.satellite_cli refresh --layer all\npython -m live_engine.satellite_cli export")
    st.write("Hosted imagery configured" if hosted_url() else "Hosted imagery not configured")
    st.caption("Refresh is an explicit local/scheduled action. Dashboard reruns do not contact NASA.")
def orbit_page():
    import plotly.graph_objects as go
    from .satellite_orbit import SAMPLE_LINE1,SAMPLE_LINE2,SAMPLE_TIME,SAMPLE_NAME,SAMPLE_SOURCE,track,segments,track_kml
    st.title("Satellite orbital ground tracks")
    st.write("SGP4 prediction from orbital elements; not live telemetry. Use elements near the requested UTC time.")
    mode=st.radio("Orbital elements",["Historical ISS example","User-provided TLE"])
    if mode=="Historical ISS example":
        line1,line2,start,name=SAMPLE_LINE1,SAMPLE_LINE2,SAMPLE_TIME,SAMPLE_NAME
        st.info("Historical ISS example from 2014. This is not a current ISS position.")
        st.markdown(f"[Historical TLE source]({SAMPLE_SOURCE})")
    else:
        name=st.text_input("Satellite name","User-provided satellite")
        line1=st.text_input("TLE line 1")
        line2=st.text_input("TLE line 2")
        start=st.text_input("Start UTC (YYYY-MM-DDTHH:MM:SSZ)")
        st.markdown("[CelesTrak orbital elements](https://celestrak.org/NORAD/elements/)")
        if not line1 or not line2 or not start:return
    minutes=st.slider("Track duration (minutes)",10,360,100,10)
    try:result=track(line1,line2,start,minutes,name=name)
    except Exception as exc:st.warning(str(exc));return
    fig=go.Figure()
    for group in segments(result["points"]):
        fig.add_trace(go.Scatter(x=[p["lon"] for p in group],y=[p["lat"] for p in group],mode="lines+markers",showlegend=False,customdata=[[p["utc"],p["alt_km"]] for p in group],hovertemplate="%{customdata[0]}<br>Altitude %{customdata[1]:.1f} km"))
    fig.update_layout(xaxis=dict(title="Longitude (°)",range=[-180,180]),yaxis=dict(title="Latitude (°)",range=[-90,90]),height=450)
    st.plotly_chart(fig,use_container_width=True)
    st.caption(f"Epoch: {result['epoch']}. {result['method']}")
    st.dataframe(result["points"],hide_index=True)
    st.download_button("Download predicted ground track KML",track_kml(result),file_name="satellite_ground_track.kml",mime="application/vnd.google-earth.kml+xml")

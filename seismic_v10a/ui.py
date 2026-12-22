"""Streamlit pages; avoids Cesium and WebGL by using SVG Plotly graphs."""
import csv, io, json, math
from datetime import datetime
import streamlit as st
import plotly.graph_objects as go
from .core import UTC, IST, REGION, TOWNS, bounds, select, density, timestamp, magnitude_ml, magnitude_mw
from .providers import fetch, fetch_plates, load_archive, SOURCES, ROOT, line_features, bundled_plates, parse_manual_catalogue
from .kml import make_kml

@st.cache_data(ttl=60,show_spinner=False)
def catalogue(feed):
    try:
        return fetch(feed), "Retrieved from USGS", None
    except Exception as error:
        try:
            return load_archive(feed), "ARCHIVE fallback (not live)", type(error).__name__
        except Exception:
            return None, "Unavailable", type(error).__name__

@st.cache_data(ttl=86400,show_spinner=False)
def plate_lines():
    try: return fetch_plates(), None
    except Exception as error: return [], type(error).__name__

def links():
    for name, kind, url in SOURCES:
        st.markdown(f"**[{name}]({url})** — {kind}")

def plot_map(rows=(),lines=(),cells=(),wide=False):
    fig=go.Figure()
    peak=max((c["per_million_km2"] for c in cells),default=1)
    for c in cells:
        x,y,s=c["west"],c["south"],c["step"]
        fig.add_trace(go.Scatter(x=[x,x+s,x+s,x,x],y=[y,y,y+s,y+s,y],
            mode="lines",fill="toself",fillcolor=f"rgba(240,116,36,{0.15+0.7*c['per_million_km2']/peak:.2f})",
            line=dict(width=1,color="#bd7a22"),name=f"{c['count']} events",
            text=f"{c['per_million_km2']:.1f} events/million km²",hoverinfo="text",showlegend=False))
    for i,(name,coords) in enumerate(lines):
        # Split antimeridian crossings rather than drawing across the world.
        x,y=[],[]
        last=None
        for lon,lat in coords:
            if last is not None and abs(lon-last)>180: x.append(None);y.append(None)
            x.append(lon);y.append(lat);last=lon
        fig.add_trace(go.Scatter(x=x,y=y,mode="lines",line=dict(color="#f15b5c",width=1.8),
                                 name=name,hoverinfo="name",showlegend=False))
    fig.add_trace(go.Scatter(x=[p[1] for p in TOWNS.values()],y=[p[0] for p in TOWNS.values()],
                             mode="markers+text",text=list(TOWNS),textposition=["top center","middle right","bottom center"],
                             marker=dict(size=10,color="#27b4af",symbol="diamond"),name="Approximate town centres"))
    if rows:
        fig.add_trace(go.Scatter(x=[e["lon"] for e in rows],y=[e["lat"] for e in rows],
            mode="markers",marker=dict(size=[max(7,min(28,8+3*(e["mag"] or 0))) for e in rows],
                                      color=[e["depth_km"] for e in rows],colorscale="Viridis",showscale=True,
                                      colorbar=dict(title="Depth km"),line=dict(width=1,color="white")),
            text=[f"{e['mag_type']} {e['mag']}<br>{e['place']}<br>{e['time_utc']}<br>Depth {e['depth_km']} km" for e in rows],
            hoverinfo="text",name="Reported epicentres"))
    fig.update_layout(height=570,dragmode="pan",margin=dict(l=12,r=12,t=20,b=12),
                      xaxis=dict(title="Longitude (°E)",range=[55,105] if wide else None,showgrid=True),
                      yaxis=dict(title="Latitude (°N)",range=[0,45] if wide else None,scaleanchor="x",scaleratio=1),
                      legend=dict(orientation="h",y=1.06))
    st.plotly_chart(fig,use_container_width=True,config={"scrollZoom":True})
    st.caption("Geographic coordinate plot • SVG rendering, no WebGL. Red lines are source geological geometry, if available; town points are not stations. No streets or coastlines in this coordinate plot.")

def geology():
    st.title("Karnataka tectonic structures")
    st.write("The three towns lie in the interior of the Indian Plate. Ancient crust and local faults do not imply a present-day plate boundary or a confirmed earthquake source.")
    st.image(str(ROOT/"data/seismic/assets/tectonic_context.png"), caption="Original educational schematic, not a georeferenced boundary map.")
    st.image(str(ROOT/"data/seismic/assets/intraplate_cross_section.png"),caption="Conceptual cross-section; not a measured local subsurface profile.")
    st.markdown("**USGS plate boundaries** — Bird (2003); DeMets et al. (2010); USGS Seismicity of the Earth Map Series.")
    st.image(str(ROOT/"data/seismic/assets/south_asia_plate_boundaries.png"),caption="Bird PB2002 actual plate-boundary coordinates (2003 model), GeoJSON conversion fraxen, ODC-BY 1.0. No local fault traces inferred.")
    lines=bundled_plates()
    source="Bird PB2002 (2003), fraxen GeoJSON, ODC-BY 1.0"
    st.markdown("[Plate dataset and attribution](https://github.com/fraxen/tectonicplates)")
    if st.checkbox("Request current USGS published boundary geometry instead",value=False):
        remote,error=plate_lines()
        if error: st.warning("USGS boundary geometry unavailable: "+error+". Displaying bundled PB2002 geometry instead.")
        else: lines=remote;source="USGS plate boundary service (Bird; DeMets et al.)"
    st.caption("Displayed plate geometry: "+source)
    local=st.file_uploader("Optional verified GSI/GEM local fault GeoJSON (WGS84)",type=["geojson","json"])
    actual=list(lines)
    if local:
        st.caption("Uploaded data is user-supplied; independently verify geometry, version, attribution and licence. GEM requires CC BY-SA 4.0.")
        try:
            if local.size>20_000_000: raise ValueError("File exceeds 20 MB")
            actual.extend(line_features(json.loads(local.getvalue())))
        except Exception as e: st.error(f"Geometry rejected: {e}")
    plot_map(lines=actual,wide=True)
    st.download_button("Download map layers for Google Earth",make_kml(lines=actual,description=source+"; user-uploaded line geometry unverified. Static geometry, not live plate motion."),"karnataka_tectonic_layers.kml","application/vnd.google-earth.kml+xml")
    links()

def show_catalogue(town=None,density_only=False):
    center=TOWNS[town] if town else REGION
    st.title((town+" seismic activity") if town else ("Regional seismic event density" if density_only else "Live Karnataka earthquake monitor"))
    st.warning("Reported earthquakes, not predictions or emergency alerts. A missing event or unavailable feed is not evidence of no shaking.")
    radius=st.slider("Search radius around selected centre (km)",25,500,150,25)
    window=st.selectbox("Time window",["Today (IST)","Past 24 hours","Past 7 days","Past 30 days"])
    minimum=st.slider("Minimum reported magnitude",-2.0,8.0,0.0,0.1)
    step=st.selectbox("Density cell size (degrees)",[0.25,0.1,0.5,1.0,10.0],index=0)
    auto=st.checkbox("Auto-refresh every 60 seconds",value=True)
    if st.button("Refresh now"): catalogue.clear()
    feed={"Today (IST)":"all_day","Past 24 hours":"all_week","Past 7 days":"all_month","Past 30 days":"all_month"}[window]
    @st.fragment(run_every="60s" if auto else None)
    def live():
        snapshot,status,error=catalogue(feed)
        st.caption("USGS • "+status)
        if not snapshot:
            st.error(f"Provider unavailable ({error}). No data shown.");return
        now=datetime.now(UTC)
        provider=timestamp(snapshot["provider_time"])
        age=(now-provider).total_seconds()
        st.write(f"Provider time (UTC): {snapshot['provider_time']} · Retrieved (UTC): {snapshot['retrieved_utc']}")
        st.caption(snapshot["url"])
        if age>300 or age< -120 or error:
            st.warning("Feed/archive may be stale or provider clock inconsistent. Do not interpret as current coverage.")
        if snapshot.get("invalid_rows"):
            st.warning(f"Rejected malformed records: {snapshot['invalid_rows']}")
        start,end=bounds(window,now)
        # Never imply a stale archive covers time after its provider timestamp.
        end=min(end,provider)
        if end<start:
            st.error("Archive predates the selected time window. Select the older window or reconnect.");return
        chosen=select(snapshot["events"],center,radius,start,end,minimum)
        st.caption(f"Selected interval (IST): {start.astimezone(IST):%Y-%m-%d %H:%M} – {end.astimezone(IST):%Y-%m-%d %H:%M}. Rolling feed coverage is limited; provider reporting latency varies.")
        a,b,c=st.columns(3)
        a.metric("Selected reports",len(chosen))
        top=max((e for e in chosen if e["mag"] is not None),key=lambda e:e["mag"],default=None)
        b.metric("Largest reported magnitude",f"{top['mag']:.1f} {top['mag_type']}" if top else "—")
        c.metric("Nearest epicentre",f"{min(e['distance_km'] for e in chosen):.1f} km" if chosen else "—")
        if not chosen: st.info("No matching USGS catalogue reports in the available feed and selected filters. Check NCS and KSNDMC for local detections.")
        cells=density(chosen,step)
        plot_map(chosen,cells=cells)
        st.caption("Occupied cell count / full spherical grid-cell area × 1,000,000. Darker orange = higher reported density, scaled to this selection. Cells intersecting the search radius are not fully sampled; map is not a risk or recurrence estimate.")
        if chosen:
            fig=go.Figure()
            for typ in sorted(set(e["mag_type"] for e in chosen)):
                subset=[e for e in chosen if e["mag_type"]==typ]
                fig.add_trace(go.Scatter(x=[e["time_utc"] for e in subset],y=[e["mag"] for e in subset],mode="markers",name=typ))
            fig.update_layout(title="Reported magnitude timeline (UTC)",xaxis_title="UTC",yaxis_title="Reported magnitude")
            st.plotly_chart(fig,use_container_width=True)
            st.dataframe(chosen,use_container_width=True,hide_index=True)
        if cells: st.dataframe(cells,hide_index=True,use_container_width=True)
        meta=f"USGS {status}; generated {snapshot['provider_time']}; selected {start.isoformat()} to {end.isoformat()}; epicentres within {radius} km; minimum magnitude {minimum}; not a prediction."
        st.download_button("Download selected earthquake and density KML",make_kml(chosen,cells=cells,description=meta),"karnataka_seismic_selection.kml","application/vnd.google-earth.kml+xml")
    live()
    with st.expander("Other regional data sources"): links()

def waveform():
    st.title("Calibrated seismic waveform explorer")
    st.write("Upload a response-corrected seismic trace as CSV with columns time_s, amplitude_mm. The amplitude must be a Wood–Anderson-equivalent horizontal zero-to-peak displacement in mm to use the local magnitude calculator. Raw accelerometer counts are not valid inputs.")
    uploaded=st.file_uploader("Calibrated waveform CSV",type="csv")
    if not uploaded:
        st.info("No station waveform loaded. Find station/channel metadata and permitted data through EarthScope or request NCS/KSNDMC data.")
        links();return
    try:
        if uploaded.size>10_000_000: raise ValueError("CSV limit 10 MB")
        reader=csv.DictReader(io.StringIO(uploaded.getvalue().decode("utf-8-sig")))
        times=[];amps=[]
        for row in reader:
            t,a=float(row["time_s"]),float(row["amplitude_mm"])
            if not math.isfinite(t) or not math.isfinite(a) or (times and t<=times[-1]): raise ValueError("Finite, increasing sample times required")
            times.append(t);amps.append(a)
            if len(times)>200000: raise ValueError("Max 200,000 samples")
        if len(times)<2: raise ValueError("Two samples required")
        fig=go.Figure(go.Scatter(x=times,y=amps,mode="lines"))
        fig.update_layout(xaxis_title="Time (seconds)",yaxis_title="Calibrated amplitude (mm)")
        st.plotly_chart(fig,use_container_width=True)
        a=max(abs(x) for x in amps)
        st.metric("Maximum absolute amplitude (mm)",f"{a:.7g}")
        st.caption("Requires suitable waveform baseline, window, quality control, instrument response and regional calibration. Maximum amplitude alone is not an earthquake magnitude.")
        if st.checkbox("I confirm this waveform has a calibrated zero baseline and Wood–Anderson-equivalent response"):
            magnitude_form(default=a)
    except (ValueError,KeyError,UnicodeError,TypeError) as e: st.error(f"Invalid waveform: {e}")

def magnitude_form(default=0.01):
    a=st.number_input("Calibrated amplitude A (mm)",min_value=0.0,value=float(default),format="%.9f")
    a0=st.number_input("Region- and distance-calibrated reference A0 (mm)",min_value=0.0,value=0.0,format="%.9f")
    correction=st.number_input("Validated station correction (magnitude units; 0 if not applicable)",value=0.0)
    if a>0 and a0>0: st.metric("Calculated local magnitude (ML)",f"{magnitude_ml(a,a0,correction):.3f}")
    else: st.info("Enter a positive calibrated reference amplitude to calculate ML. No assumed Karnataka attenuation relationship is supplied.")

def magnitude_page():
    st.title("Earthquake magnitude calculation")
    st.write("ML = log10(A/A0) + station correction. Use compatible calibrated amplitudes and a validated regional reference, not raw sensor readings.")
    magnitude_form()
    st.subheader("Moment magnitude (Mw)")
    moment=st.number_input("Seismic moment M0 (N·m)",min_value=0.0,value=0.0,format="%.3e")
    if moment>0: st.metric("Calculated Mw",f"{magnitude_mw(moment):.3f}")
    st.caption("Mw requires seismic moment determined independently. Neither calculator predicts earthquake occurrence.")

def status_page():
    st.title("Seismic data and tectonic monitoring status")
    snap,status,error=catalogue("all_day")
    st.write(status)
    if snap:
        st.json({k:v for k,v in snap.items() if k!="events"} | {"event_count":len(snap["events"])})
    else: st.error("USGS retrieval not available: "+str(error))
    st.write("Tectonic geometry is relatively static. GNSS detects crustal displacement; earthquake catalogues record events, not continuous plate motion.")
    links()
    manual_ncs()

def manual_ncs():
    st.subheader("Separate regional catalogue import")
    st.caption("If NCS or KSNDMC reports a local event missing from USGS, transcribe the official report into the CSV template. Import is manual, not a live feed; source URLs are required. These records are never added to USGS density counts.")
    template="event_id,time_utc,latitude,longitude,depth_km,magnitude,magnitude_type,place,source_url\n"
    st.download_button("Download empty catalogue template",template,"regional_event_import.csv","text/csv")
    file=st.file_uploader("Official-report transcription CSV",type="csv")
    if file:
        try:
            if file.size>5_000_000:raise ValueError("5 MB limit")
            rows=parse_manual_catalogue(file.getvalue().decode("utf-8-sig"))
            st.warning("User-entered reports; accuracy and source identity not independently verified.")
            if rows:
                plot_map(rows)
                st.dataframe(rows,use_container_width=True)
                st.download_button("Export imported reports KML",make_kml(rows,description="User-transcribed reports; not independently verified; not live"),"manual_regional_events.kml","application/vnd.google-earth.kml+xml")
            else: st.info("Empty import template.")
        except Exception as e:st.error(f"Import rejected: {e}")

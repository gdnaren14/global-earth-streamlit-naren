"""Offline-first Streamlit geophysics pages; SVG/CPU plots, no Cesium or WebGL requirement."""
from pathlib import Path
import os,json,math
from datetime import datetime
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from .geophys_catalog import CATALOG
from .geophys_store import manifest,get,tec_catalogue,sha
from .geophys_remote import read_index,read_product
from .geophys_models import (wmm_grid,WMM_FIELDS,WMM_SOURCE,gravity_grid,normal_gravity,
    seismic_density,drift_track,tsunami_curve,tsunami_speed,geothermal_profile,
    heatflow_csv,tec_csv,split_line,sample)
from .geophys_render import map_rgba,globe_rgba,legend_png,limits,line_png
from .geophys_kml import (grid_kmz,point_kmz,lines_kmz,chart_kmz,series_image,SERIES_FIELDS,series_xy)
from .geophys_export import grid_spec,model_meta

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"data/geophys"
ARCHIVE=BASE/"archived"
LOCAL=BASE/"live"
@st.cache_data(ttl=300,max_entries=6,show_spinner=False)
def hosted_index(url):return read_index(url)
@st.cache_data(ttl=300,max_entries=12,show_spinner=False)
def hosted_product(url,idx,key):return read_product(url,idx,key)
@st.cache_data(max_entries=20,show_spinner=False)
def local_product(root,key,digest):return get(root,key)

def hosted_url():
    u=os.environ.get("GEOPHYS_INDEX_URL","")
    if not u:
        try:u=st.secrets.get("GEOPHYS_INDEX_URL","")
        except (FileNotFoundError,KeyError):pass
    return u

def providers(key):
    a=[]
    for label,root in [("Local refreshed data",LOCAL),("Bundled provider archive",ARCHIVE)]:
        try:
            meta=manifest(root)["products"].get(key)
            if meta:a.append((label,root,meta))
        except Exception:pass
    return a

def get_data(key,show=True):
    entries=providers(key);opts=[e[0] for e in entries];url=hosted_url()
    if url:opts.insert(0,"Configured hosted archive")
    if not opts:
        if show:
            st.warning("No verified numerical frame is available for this product. No synthetic values are substituted.")
            st.code(f"python -m live_engine.geophys_cli refresh --layer {key}")
        return None
    name=st.radio("Data source",opts,key=f"source_{key}") if show else opts[-1]
    try:
        if name=="Configured hosted archive":
            idx=hosted_index(url)
            if key not in idx["products"]:
                if show:st.warning("Product is missing from the configured publisher. Select the bundled archive if available.")
                return None
            d,m=hosted_product(url,idx,key)
        else:
            _,root,meta=next(e for e in entries if e[0]==name)
            d,m=local_product(str(root),key,meta["sha256"])
        if show:
            st.info(f"{name} · {m['kind'].replace('_',' ')} · provider time: {m['valid_time']}")
            st.caption(m["note"])
            # Label publisher/retrieval timestamp separately; never imply an archived feed is current.
            with st.expander("Data provenance"):st.json(m)
        return d,m
    except Exception as e:
        if show:st.warning(f"Data verification failed: {e}")
        return None

def context_plates():
    try:
        m=manifest(ARCHIVE)["products"]["plates"]
        return local_product(str(ARCHIVE),"plates",m["sha256"])[0].data
    except Exception:return []

def vector_plot(points=None,lines=None,track=None,hover=None):
    fig=go.Figure()
    if lines:
        x=[];y=[]
        for r in lines:
            for part in split_line(r["points"]):
                for a,b in part:x.append(a);y.append(b)
                x.append(None);y.append(None)
        fig.add_trace(go.Scatter(x=x,y=y,mode="lines",line=dict(color="#7493a9",width=1),name="PB2002 boundaries",hoverinfo="skip"))
    if points:
        size=[min(14,max(5,(p.get("magnitude") or 0)*1.65)) if "magnitude" in p else 7 for p in points]
        labels=[hover(p) if hover else p.get("name","") for p in points]
        fig.add_trace(go.Scatter(x=[p["lon"] for p in points],y=[p["lat"] for p in points],text=labels,
            mode="markers",marker=dict(size=size,color="#e8ad60",opacity=.8,line=dict(width=.3,color="#fdfaf0")),name="Catalogue points",hovertemplate="%{text}<br>%{y:.3f}°, %{x:.3f}°<extra></extra>"))
    if track:
        for part in split_line([(r["lon"],r["lat"]) for r in track]):
            fig.add_trace(go.Scatter(x=[p[0] for p in part],y=[p[1] for p in part],mode="lines+markers",line=dict(color="#ba5d34"),marker=dict(size=3),name="Hypothetical track",showlegend=False))
    fig.update_layout(height=490,margin=dict(l=15,r=15,t=10,b=25),xaxis=dict(range=[-180,180],title="Longitude (°)",dtick=60,constrain="domain"),yaxis=dict(range=[-90,90],title="Latitude (°)",dtick=30,scaleanchor="x",scaleratio=1))
    st.plotly_chart(fig,use_container_width=True)
    if lines:st.caption("Boundary source: Bird (2003), Hugo Ahlenius/Nordpil, ODC Attribution 1.0. Coordinate plot; not a live fault map.")

def grid_panel(title,grid,meta,scale=None,style="thermal"):
    scale=limits(grid,style,scale)
    p=st.radio("Projection",["Geographic map","CPU-rendered globe"],horizontal=True,key="projection")
    if p=="Geographic map":img=map_rgba(grid,scale,style)
    else:
        a,b=st.columns(2);lon=a.slider("Central longitude",-180,180,0,5);lat=b.slider("Central latitude",-90,90,0,5)
        img=globe_rgba(grid,scale,style,lon,lat)
    st.image(img,caption="Nearest native cell; transparent = missing/outside globe.",use_container_width=p=="Geographic map")
    st.image(legend_png(title,grid.unit,scale,style))
    a,b=st.columns(2);x=a.number_input("Sample longitude (°)",-180.,180.,0.,1.);y=b.number_input("Sample latitude (°)",-90.,90.,0.,1.)
    z=float(sample(grid,x,y));st.write(f"Nearest native value: {z:.4g} {grid.unit}" if math.isfinite(z) else "Nearest native value: missing")
    st.download_button("Download Google Earth Pro KMZ",grid_kmz(title,grid,meta,scale,style),file_name="geophysical_grid.kmz",mime="application/vnd.google-earth.kmz")

def series_plot(key,field,d,m):
    rows=d.data;title,unit,step=SERIES_FIELDS[key][field]
    # Insert gaps for missing samples and for timestamps beyond nominal cadence.
    x=[];y=[];last=None
    for r in rows:
        t=datetime.fromisoformat(r["time"].replace("Z","+00:00"))
        if last is not None and (t-last).total_seconds()/3600>step*2.1:
            x.append(t);y.append(None)
        x.append(t);y.append(r.get(field));last=t
    fig=go.Figure(go.Scatter(x=x,y=y,mode="lines+markers",marker=dict(size=3),connectgaps=False,name=title))
    fig.update_layout(height=380,xaxis_title="UTC",yaxis_title=unit,margin=dict(t=15))
    st.plotly_chart(fig,use_container_width=True)
    st.dataframe(rows[-100:],use_container_width=True,hide_index=True)
    if any(v is not None for v in y):
        st.download_button("Download non-geographic chart KMZ",chart_kmz(title,series_image(key,rows,field),{**m,"unit":unit}),file_name=f"{key}_{field}.kmz",mime="application/vnd.google-earth.kmz")

def earthquakes_page(density=False):
    st.title("Reported seismic event density" if density else "Global earthquake catalogue")
    r=get_data("earthquakes")
    if not r:return
    d,m=r
    lo=st.slider("Minimum reported magnitude", -2.,8.,2.5,.5)
    rows=[p for p in d.data if p["magnitude"] is not None and p["magnitude"]>=lo]
    a,b=st.columns(2);a.metric("Reported earthquakes in archive",d.count);b.metric("Selected with magnitude",len(rows))
    if density:
        g,n=seismic_density(d.data,lo)
        note="Counts per million km² in 10° cells over the reported feed window. Detection coverage differs. This is not seismic risk, a recurrence estimate or a forecast."
        st.warning(note)
        grid_panel("Catalogue event density",g,{**m,"kind":"derived_catalogue_statistic","note":note,"minimum_magnitude":lo})
    else:
        vector_plot(rows,context_plates(),hover=lambda p:f"M {p['magnitude']:g} — {p['place']} | depth {p['depth_km']:.1f} km | {p['time']}")
        st.dataframe(rows[-250:][::-1],use_container_width=True,hide_index=True)
        st.download_button("Download reported earthquakes KMZ",point_kmz("Reported earthquakes",rows,{**m,"minimum_magnitude":lo},"earthquakes"),file_name="earthquakes.kmz",mime="application/vnd.google-earth.kmz")
    st.markdown("[USGS earthquake information](https://earthquake.usgs.gov/earthquakes/)")

def plates_page():
    st.title("Tectonic plate boundaries — PB2002")
    r=get_data("plates")
    if not r:return
    d,m=r;st.metric("Line features",d.count)
    vector_plot(lines=d.data)
    st.dataframe([{"name":r["name"],"type":r["type"],"vertices":len(r["points"])} for r in d.data],hide_index=True)
    st.download_button("Download tectonic boundary KMZ",lines_kmz(m["title"],d.data,m),file_name="plates.kmz",mime="application/vnd.google-earth.kmz")

def volcano_page():
    st.title("Holocene volcano reference catalogue")
    r=get_data("volcanoes")
    if not r:return
    d,m=r
    sub=st.text_input("Filter volcano or country").casefold()
    rows=[p for p in d.data if sub in (p["name"]+" "+p["country"]).casefold()]
    st.metric("Catalogue entries selected",len(rows))
    vector_plot(rows,context_plates(),hover=lambda p:p["name"]+" — "+p["country"])
    st.dataframe(rows,use_container_width=True,hide_index=True)
    st.download_button("Download selected volcano catalogue KMZ",point_kmz(m["title"],rows,m,"volcanoes"),file_name="volcanoes.kmz",mime="application/vnd.google-earth.kmz")
    st.markdown("[Smithsonian GVP current reports](https://volcano.si.edu/reports_weekly.cfm)")

def drift_page():
    st.title("Continental drift — hypothetical rigid rotation")
    note="Educational scenario using an arbitrary Euler pole and angular rate. It is not a measured plate velocity, historical continental reconstruction or forecast."
    st.warning(note)
    a,b=st.columns(2);x=a.number_input("Initial longitude",-180.,180.,30.);y=b.number_input("Initial latitude",-90.,90.,10.)
    a,b=st.columns(2);px=a.number_input("Euler pole longitude",-180.,180.,0.);py=b.number_input("Euler pole latitude",-90.,90.,90.)
    rate=st.slider("Angular rate (°/Myr)",-5.,5.,1.,.1);myr=st.slider("Elapsed million years",-100,100,20)
    rows=drift_track(x,y,px,py,rate,myr)
    vector_plot(lines=context_plates(),track=rows)
    st.dataframe(rows[::10],hide_index=True)
    m=model_meta("Hypothetical Euler rotation","Rodrigues rotation","educational_scenario",note)
    line=[{"name":m["title"],"points":[(r["lon"],r["lat"]) for r in rows]}]
    st.download_button("Download illustrative track KMZ",lines_kmz(m["title"],line,m),file_name="hypothetical_drift.kmz",mime="application/vnd.google-earth.kmz")

def tsunami_page():
    st.title("Tsunami propagation — idealized wave-speed experiment")
    note="Uniform-depth, unbounded ocean; no real earthquake source, bathymetric path, coastal arrival, wave height or inundation. Never use for warnings or safety decisions."
    st.warning(note)
    depth=st.slider("Uniform water depth (m)",100,8000,4000,100);dist=st.slider("Idealized maximum distance (km)",100,15000,5000,100)
    x,y=tsunami_curve(depth,dist)
    st.metric("Theoretical shallow-water speed (km/h)",f"{tsunami_speed(depth)*3.6:.1f}")
    fig=go.Figure(go.Scatter(x=x,y=y,mode="lines"));fig.update_layout(xaxis_title="Idealized distance (km)",yaxis_title="Elapsed time (h)",height=360)
    st.plotly_chart(fig,use_container_width=True)
    m=model_meta("Idealized shallow-water propagation","c = sqrt(g h)","educational_scenario",note)
    st.download_button("Download theory chart KMZ",chart_kmz(m["title"],line_png(m["title"],x,y,"Distance (km)","Hours","Not an arrival forecast"),m),file_name="tsunami_theory.kmz",mime="application/vnd.google-earth.kmz")
    st.markdown("[NOAA tsunami warnings and information](https://www.tsunami.gov/)")

@st.cache_data(max_entries=24,show_spinner=False)
def mag_grid(year,field,alt):return wmm_grid(year,field,alt)

def magnetic_page():
    st.title("Earth's main magnetic field — WMM2025")
    st.info("NOAA/BGS World Magnetic Model 2025; model estimates, not real-time magnetometer observations. Not a navigation aid. Declination cells with horizontal intensity below 2,000 nT are masked.")
    field=st.selectbox("Magnetic component",list(WMM_FIELDS));year=st.slider("Decimal year",2025.,2029.9,2026.,.1)
    alt=st.slider("Ellipsoid altitude (km)",0,850,0,10)
    g=mag_grid(year,field,float(alt))
    if field.startswith("declination"):scale,style=(-180,180),"diverging"
    elif field.startswith("inclination"):scale,style=(-90,90),"diverging"
    else:scale,style=limits(g),"thermal"
    m=model_meta("WMM2025 "+field,WMM_SOURCE,"reference_model","5° point sampling; declination blackout masked; not live or a navigation product.",str(year)+" decimal year")
    grid_panel(m["title"],g,m,scale,style)
    st.markdown("[NOAA NCEI World Magnetic Model](https://www.ncei.noaa.gov/products/world-magnetic-model)")

def gravity_page():
    st.title("WGS84 normal gravity")
    note="Somigliana normal gravity at the reference ellipsoid. Latitude dependence includes reference rotation; not observed local gravity, a geoid, or a gravity anomaly."
    st.info(note);g=gravity_grid()
    m=model_meta("WGS84 normal gravity","Somigliana formula","reference_model",note)
    grid_panel(m["title"],g,m,(9.78,9.833))

def kp_page():
    st.title("Geomagnetic activity — planetary Kp")
    r=get_data("kp")
    if r:series_plot("kp","Kp",*r)

def solar_wind_page():
    st.title("Solar wind and interplanetary magnetic field")
    key=st.radio("Measurement family",["wind","mag"],format_func=lambda k:"Solar-wind plasma" if k=="wind" else "Interplanetary magnetic field")
    r=get_data(key)
    if r:
        field=st.selectbox("Measurement",list(SERIES_FIELDS[key]),format_func=lambda f:SERIES_FIELDS[key][f][0]);series_plot(key,field,*r)

def grid_provider_page(key):
    st.title(CATALOG[key].title);r=get_data(key)
    if r:
        d,m=r;scale,style=grid_spec(key,d.data);grid_panel(m["title"],d.data,m,scale,style)

def tec_page():
    st.title("Ionospheric total electron content")
    r=get_data("tec")
    if r:
        d,m=r;grid_panel(m["title"],d.data,m);return
    cat=ARCHIVE/"tec_catalogue.json"
    if cat.exists():
        try:
            raw=cat.read_bytes()
            if sha(raw)!=(ARCHIVE/"tec_catalogue_sha256.txt").read_text().strip():raise ValueError("Catalogue checksum mismatch")
            entries=tec_catalogue(raw)
            st.info(f"Verified provider catalogue: {len(entries):,} advertised frames; latest advertised {entries[-1][0]}. File download did not succeed; no numeric values are available.")
        except Exception as e:st.warning(str(e))
    st.markdown("[NOAA GloTEC data catalogue](https://services.swpc.noaa.gov/products/glotec/)")
    st.subheader("Import a prepared TEC grid")
    st.caption("CSV headers: longitude,latitude,tec_tecu. Regular WGS84 axes with a periodic longitude grid; blank cells are missing.")
    src=st.text_input("Data source citation");stamp=st.text_input("UTC valid timestamp (ISO 8601)")
    up=st.file_uploader("TEC CSV",type=["csv"])
    if up and src and stamp:
        try:g,m=tec_csv(up.getvalue(),stamp,src);grid_panel("User-supplied TEC",g,m)
        except Exception as e:st.warning(f"Import rejected: {e}")

def geothermal_page():
    st.title("Geothermal heat flow — scenario and station imports")
    note="The conductive profile is illustrative, not a measured geothermal map or drilling assessment."
    st.warning(note)
    a,b=st.columns(2);surface=a.slider("Surface temperature (°C)",-30,60,15);gradient=b.slider("Gradient (°C/km)",0,100,25)
    a,b=st.columns(2);k=a.slider("Thermal conductivity (W/m/K)",.5,8.,2.5,.1);z=b.slider("Profile depth (km)",.5,10.,5.,.5)
    x,y,q=geothermal_profile(surface,gradient,k,z)
    st.metric("Illustrative conductive heat flux (mW/m²)",f"{q:.2f}")
    fig=go.Figure(go.Scatter(x=y,y=x,mode="lines"));fig.update_layout(xaxis_title="Temperature (°C)",yaxis=dict(title="Depth (km)",autorange="reversed"),height=340);st.plotly_chart(fig,use_container_width=True)
    m=model_meta("Illustrative conductive geotherm","Fourier conduction","educational_scenario",note)
    st.download_button("Download theory chart KMZ",chart_kmz(m["title"],line_png(m["title"],x,y,"Depth (km)","Temperature (°C)","Scenario only"),m),file_name="geothermal_theory.kmz",mime="application/vnd.google-earth.kmz")
    st.subheader("Compare imported station heat-flow values")
    st.caption("CSV: station,longitude,latitude,heat_flow_mw_m2. Anomaly is station value minus your chosen baseline, not an independently validated anomaly product.")
    ref=st.number_input("Reference heat flow (mW/m²)",0.,1000.,65.);source=st.text_input("Station data source citation")
    up=st.file_uploader("Station CSV",type=["csv"])
    if up and source:
        try:
            rows=heatflow_csv(up.getvalue(),ref);vector_plot(rows,context_plates(),hover=lambda p:f"{p['name']}: {p['anomaly_mw_m2']:+.2f} mW/m²")
            st.dataframe(rows,hide_index=True);m=model_meta("User-supplied heat-flow anomalies",source,"user_supplied_unverified","Station minus chosen scalar baseline; not independently verified.")
            st.download_button("Download station KMZ",point_kmz(m["title"],rows,m,"station"),file_name="heatflow_stations.kmz",mime="application/vnd.google-earth.kmz")
        except Exception as e:st.warning(f"Import rejected: {e}")

def status_page(dashboard=False):
    st.title("Global geophysical digital twin" if dashboard else "Geophysical data status")
    st.write("Reported seismic events, reference tectonics and volcanoes, space-weather observations/models, numerical reference fields and clearly separated educational scenarios.")
    roots=[("Bundled provider archive",ARCHIVE),("Locally refreshed archive",LOCAL)]
    for label,root in roots:
        st.subheader(label)
        try:idx=manifest(root)["products"]
        except Exception as e:st.warning(str(e));continue
        report={}
        if (root/"last_refresh.json").exists():
            try:report=json.loads((root/"last_refresh.json").read_bytes()).get("results",{})
            except Exception:pass
        rows=[]
        for key,p in CATALOG.items():
            m=idx.get(key,{})
            rows.append({"Product":p.title,"Class":p.kind,"Provider time":m.get("valid_time","Unavailable"),"Count":m.get("count"),"Last acquisition":report.get(key,{}).get("status","Not attempted")})
        st.dataframe(rows,hide_index=True,use_container_width=True)
        if report and not dashboard:
            with st.expander("Acquisition report"):st.json(report)
    st.caption("Hosted archive configured" if hosted_url() else "Hosted archive not configured. Streamlit page reruns never fetch raw provider endpoints.")
    st.code("python -m live_engine.geophys_cli refresh --layer earthquakes kp wind mag aurora\npython -m live_engine.geophys_cli export")

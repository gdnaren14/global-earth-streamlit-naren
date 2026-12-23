"""Regional geological GIS pages. Imported datasets remain clearly labeled."""
import os,hashlib,json
from datetime import datetime,timezone
import streamlit as st
import streamlit.components.v1 as components
from live_engine.tectonic_v10a import engine as a,kml as old_kml
from . import gis,providers,analysis_tools, map_view, exports
TITLES=["Authorized NCS Catalogue Gateway","Karnataka District GIS Import","Geological Fault and Bedrock Layers","District Seismic History","Seismic Station Metadata and Sample Status","USGS ShakeMap Intensity","Earthquake Timeline Playback","Regional Hypocentre Transect","Regional GIS Google Earth Export","Integrated Regional GIS Monitor"]
ROOT=a.ROOT
@st.cache_data(ttl=300,show_spinner=False)
def usgs(days,minmag):return a.fetch_catalogue("Karnataka and surroundings",days,minmag)
@st.cache_data(ttl=300,show_spinner=False)
def ncs_connector():return providers.authorized_catalogue()
@st.cache_data(ttl=900,show_spinner=False)
def station_data():return providers.station_metadata()
@st.cache_data(ttl=300,show_spinner=False)
def mmi_data(id):return providers.fetch_intensity(id)
@st.cache_data(show_spinner=False)
def baseline():
    b=[{"type":"Feature","geometry":{"type":"LineString","coordinates":x["coordinates"]},"properties":{"name":x["name"]}} for x in a.select_boundaries("IN")]
    coasts=a.load("coastlines.geojson")["features"]
    refs=[{"type":"Feature","geometry":{"type":"Point","coordinates":[x["lon"],x["lat"]]},"properties":{"name":x["district"],"plate":x["plate"]}} for x in a.districts()]
    return [dict(name="Natural Earth coastline",features=coasts,color="#8298a8",provenance="Natural Earth 1:110m"),
            dict(name="PB2002 model boundaries",features=b,color="#f3b665",provenance="PB2002 Bird 2003, fraxen conversion ODC-BY"),
            dict(name="District HQ references",features=refs,color="#63cadd",provenance="Approximate reference locations from V1.0A")]
def state():return st.session_state.setdefault("tectonic_v10b_layers",{})
def layers():return list(state().values())
def atlas(extra=None,events=None,extent=(73,79,11,19),timeline=False):
    components.html(map_view.render(baseline()+(extra or []),events or [],extent,timeline),height=700,scrolling=True)
    st.caption("WGS84 coordinate map; imported geographic geometry is displayed exactly as supplied, not certified against official legal boundaries. No WebGL.")
def table(rows):st.dataframe(rows,hide_index=True,use_container_width=True)
def fail(ex):st.error(f"Operation unavailable or input invalid: {type(ex).__name__}. {str(ex)[:250] if isinstance(ex,(ValueError,gis.GISInputError)) else 'Retry later or inspect provider configuration.'}")
def upload(kind,label):
    current=state().get(kind)
    with st.expander("Import "+label,expanded=current is None):
        st.write("Use an authorized WGS84 GeoJSON or UTF-8 KML export. Convert shapefile in QGIS to EPSG:4326 / RFC 7946 first.")
        f=st.file_uploader("GIS layer",type=["geojson","json","kml"],key=kind+"file")
        source=st.text_input("Dataset source / organisation",key=kind+"source")
        edition=st.text_input("Edition or survey date",key=kind+"edition")
        permission=st.checkbox("I have permission to use this data in this session",key=kind+"permission")
        if st.button("Validate and load",key=kind+"import"):
            if not(f and source.strip() and edition.strip() and permission):st.warning("Select file and provide source, edition and permission.")
            else:
                try:
                    raw=f.getvalue();obj=gis.read_layer(raw,f.name,kind)
                    if not obj["features"]:raise gis.GISInputError("No usable features")
                    state()[kind]=dict(name=label,color={"district":"#63bbdf","fault":"#f6a45a","geology":"#86c985"}[kind],features=obj["features"],provenance=f"Operator-supplied | {source} | {edition} | SHA256 {hashlib.sha256(raw).hexdigest()}",kind=kind)
                    st.success("Layer validated structurally; source claims are not independently authenticated.")
                except Exception as ex:fail(ex)
        if current and st.button("Remove session layer",key=kind+"remove"):
            state().pop(kind,None);st.rerun()
    current=state().get(kind)
    if current:st.write(f"{len(current['features'])} features · {current['provenance']}")
    return current
def choose_catalogue():
    mode=st.radio("Catalogue source",["Live USGS","Imported authorized catalogue","Configured authorized connector"],horizontal=True)
    if mode=="Imported authorized catalogue":
        rows=st.session_state.get("tectonic_v10b_events")
        if rows is None:st.info("Import normalized CSV on page 350 first.");return None
        st.caption("Operator-supplied dated CSV; not a live response.")
        return rows
    if mode=="Configured authorized connector":
        try:
            result=ncs_connector();st.caption("Operator-configured authorized endpoint, retrieved "+result["retrieved"]+"; provider identity has not been independently verified.");return result["events"]
        except Exception as ex:fail(ex);return None
    a1,b=st.columns(2)
    days=a1.selectbox("Lookback (days)",[1,7,30,90,365],index=2)
    minmag=b.number_input("Minimum magnitude",-2.,9.,0.,.5)
    if st.button("Clear live catalogue cache"):usgs.clear()
    try:
        result=usgs(days,minmag);st.caption("USGS catalogue retrieved UTC "+result["retrieved"]+" · regional rectangle, not district borders.")
        if result["possibly_truncated"]:st.warning("Provider limit reached; narrow query.")
        return result["events"]
    except Exception as ex:fail(ex);return None
def gateway():
    st.markdown("#### National Centre for Seismology")
    st.link_button("Official data request","https://seismo.gov.in/datasupply")
    st.link_button("Technical earthquake data request","https://seismo.gov.in/technical_reports_earthquake_data")
    st.link_button("Official NCS earthquake portal","https://riseq.seismo.gov.in/")
    st.warning("No public real-time NCS API schema or access credentials were supplied. This page supports authorized CSV import or a server-operator-configured normalized HTTPS endpoint; it is not a reverse-engineered NCS feed.")
    source=st.text_input("Authorized dataset source / request reference")
    f=st.file_uploader("Normalized authorized event CSV",type=["csv"])
    permission=st.checkbox("I have the right to use this data")
    st.download_button("Download normalized CSV header",(ROOT/"data/tectonic_v10b/templates/authorized_events.csv").read_bytes(),"authorized_events.csv","text/csv")
    if st.button("Validate and load events"):
        if not(f and source.strip() and permission):st.warning("Provide source, file and permission.")
        else:
            try:
                rows=providers.parse_events(f.getvalue(),"Operator import: "+source[:150]);st.session_state["tectonic_v10b_events"]=rows;st.success(f"{len(rows)} records imported")
            except Exception as ex:fail(ex)
    if st.session_state.get("tectonic_v10b_events") is not None:table(st.session_state["tectonic_v10b_events"])
    configured=bool(os.getenv("TECTONIC_PRIVATE_CATALOG_ENABLED")=="1" and os.getenv("NCS_AUTHORIZED_CATALOG_URL") and os.getenv("NCS_AUTHORIZED_TOKEN"))
    st.write("Authorized endpoint configured:",configured)
    if configured and st.button("Test configured authorized connector"):
        try:r=ncs_connector();st.write("Retrieved UTC",r["retrieved"]);table(r["events"])
        except Exception as ex:fail(ex)
    st.caption("On an access-controlled private deployment only, set TECTONIC_PRIVATE_CATALOG_ENABLED=1, NCS_AUTHORIZED_CATALOG_URL and NCS_AUTHORIZED_TOKEN as server environment variables after authorization. Never enable this connector in a public app. Endpoint must return normalized CSV; never commit tokens. An authorized operator must implement provider-specific format conversion.")
def district_layer():
    st.link_button("Karnataka spatial data portal","https://sujala3lri.karnataka.gov.in/")
    st.caption("District polygons are not bundled. Obtain an appropriate dated official GIS layer, check reuse permission, and import it.")
    l=upload("district","District polygons")
    if l:
        fields=sorted({k for x in l["features"] for k in x["properties"]})
        if fields:
            field=st.selectbox("District name attribute",fields,index=fields.index("name") if "name" in fields else 0)
            try:
                idx=gis.index_polygons({"features":l["features"]},field)
                names={gis.canonical(n) for n,_,_ in idx}
                expected={gis.canonical(r["district"]):r["district"] for r in a.districts()}
                st.metric("Known Karnataka district names matched",f"{len(names&expected.keys())}/31")
                missing=[expected[k] for k in expected.keys()-names];unknown=sorted(names-expected.keys())
                if missing:st.warning("Unmatched district references: "+", ".join(sorted(missing)))
                if unknown:st.warning("Unknown or differently spelled polygon labels: "+", ".join(unknown))
                st.session_state["tectonic_v10b_district_field"]=field
            except Exception as ex:fail(ex)
        else:st.warning("No label attributes in this layer.")
    atlas([l] if l else [])
def geology():
    st.link_button("GSI Bhukosh","https://bhukosh.gsi.gov.in/Bhukosh/Public")
    st.link_button("GSI dataset listing","https://data.gov.in/catalog/bhukosh")
    st.caption("Load authorized observed geological geometry. PB2002 is a separate global model and is not a local fault map.")
    fault=upload("fault","Imported fault / fracture lines");bedrock=upload("geology","Imported geological units")
    atlas([x for x in (bedrock,fault) if x])
    for l in (fault,bedrock):
        if l:
            with st.expander(l["name"]+" attributes"):table([f["properties"] for f in l["features"]])
def history():
    district=st.selectbox("District",[r["district"] for r in a.districts()])
    ev=choose_catalogue()
    if ev is None:return
    layer=state().get("district");field=st.session_state.get("tectonic_v10b_district_field")
    if layer and field:
        try:
            idx=gis.index_polygons({"features":layer["features"]},field)
            matches=[n for n,_,_ in idx if gis.canonical(n)==gis.canonical(district)]
            if not matches:st.warning("Selected district name not found in imported polygons. Check the label field and dataset.");return
            all_rows=gis.classify(ev,idx)
            rows=[r for r in all_rows if r["district_status"]=="inside" and gis.canonical(r["district"])==gis.canonical(district)]
            uncertain=[r for r in all_rows if r["district_status"] in ("overlapping_polygons","boundary_or_ambiguous") and any(gis.canonical(n)==gis.canonical(district) for n in r["district_matches"].split("; "))]
            st.caption("Point-in-polygon classification of reported epicentres against operator-supplied geometry; excludes shared borders and overlaps.")
            if uncertain:st.warning(f"{len(uncertain)} ambiguous/border records excluded; review separately.");table(uncertain)
        except Exception as ex:fail(ex);return
    else:
        st.warning("No district polygon and label field configured. Showing circular proximity to the district HQ only — not district membership.")
        center=next(r for r in a.districts() if r["district"]==district)
        radius=st.slider("HQ search radius (km)",10,200,75,5)
        rows=a.nearby(ev,center["lat"],center["lon"],radius)
    st.metric("Reported records matching selection",len(rows));table(rows)
    m=analysis_tools.monthly(rows)
    if m:st.bar_chart(m,x="month",y="reported_events")
    else:st.info("No matching records in this catalogue. This does not prove absence of earthquakes.")
    atlas(layers(),rows,timeline=True)
def stations():
    st.link_button("FDSN station service documentation","https://service.iris.edu/fdsnws/station/docs/1/")
    st.caption("Station catalogue metadata is not current station telemetry. This query does not establish an Indian network station's operational status.")
    if st.button("Fetch station metadata"):
        try:st.session_state["tectonic_station_result"]=station_data()
        except Exception as ex:fail(ex)
    result=st.session_state.get("tectonic_station_result")
    if result:
        st.caption("Retrieved UTC "+result["retrieved"])
        table(result["stations"])
        points=[{"type":"Feature","geometry":{"type":"Point","coordinates":[r["lon"],r["lat"]]},"properties":{"name":r["name"],"epoch":r["metadata_epoch"],"telemetry":r["telemetry"]}} for r in result["stations"]]
        atlas([dict(name="FDSN station metadata",features=points,color="#71dea1")])
    st.download_button("Sample-status CSV header",(ROOT/"data/tectonic_v10b/templates/station_heartbeat.csv").read_bytes(),"station_heartbeat.csv")
    f=st.file_uploader("Authorized sample / heartbeat export",type=["csv"])
    if f:
        try:
            threshold=st.slider("Recent sample threshold (seconds)",60,1800,300)
            table(providers.heartbeat(f.getvalue(),datetime.now(timezone.utc),threshold));st.caption("Freshness of supplied timestamp, not independently observed station uptime.")
        except Exception as ex:fail(ex)
def intensity():
    st.link_button("USGS ShakeMap product documentation","https://ghsc.code-pages.usgs.gov/esi/shakemap/docs2020/manual4_0/ug_products.html")
    id=st.text_input("USGS event ID",placeholder="Copy event identifier from USGS")
    st.caption("Fetches actual available USGS MMI contour products only; it does not infer intensity from magnitude or generate artificial shaking contours.")
    if st.button("Fetch MMI contours"):
        try:st.session_state["tectonic_mmi_result"]=mmi_data(id.strip())
        except Exception as ex:fail(ex)
    r=st.session_state.get("tectonic_mmi_result")
    if r:
        if id.strip()!=r["event_id"]:st.warning("Displaying previous successful event "+r["event_id"]+", not the currently edited ID.")
        st.write({k:v for k,v in r.items() if k!="layer"})
        layer=dict(name="USGS MMI contours",features=r["layer"]["features"],provenance="USGS ShakeMap "+r["event_id"]+" retrieved "+r["retrieved"],color="#f6bb5c")
        coords=[]
        for f in layer["features"]:
            g=f["geometry"]
            if g["type"]=="LineString":coords+=g["coordinates"]
            elif g["type"] in ("MultiLineString","Polygon"):coords += [p for part in g["coordinates"] for p in part]
            else:coords += [p for poly in g["coordinates"] for ring in poly for p in ring]
        xs=[p[0] for p in coords];ys=[p[1] for p in coords]
        extent=(min(xs)-.3,max(xs)+.3,min(ys)-.3,max(ys)+.3)
        atlas([layer],extent=extent)
        table([{"MMI":f["properties"]["mmi"]} for f in layer["features"]])
        st.caption("Color varies with reported MMI contour value. Contours are smoothed provider estimates, not local engineering design or risk assessments.")
        st.download_button("Download MMI KMZ",old_kml.kmz(exports.export([layer],[],layer["provenance"])),"usgs_mmi.kmz")
def timeline():
    ev=choose_catalogue()
    if ev is None:return
    st.caption("Playback is a chronological sequence of historical reported events. It does not predict future earthquake occurrence.")
    atlas(layers(),ev,timeline=True)
    table(ev)
    st.download_button("Download time-enabled KMZ",old_kml.kmz(exports.export([],ev,"Selected catalogue — time-enabled")),"quake_timeline.kmz")
def cross_section():
    ev=choose_catalogue()
    if ev is None:return
    c1,c2=st.columns(2)
    sx=c1.number_input("Start longitude",73.,79.,74.5);sy=c1.number_input("Start latitude",11.,19.,12.9)
    ex=c2.number_input("End longitude",73.,79.,76.8);ey=c2.number_input("End latitude",11.,19.,13.2)
    corridor=st.slider("Transect half-width (km)",5,150,35)
    try:
        length,rows=analysis_tools.transect(ev,[sx,sy],[ex,ey],corridor)
    except Exception as ex:fail(ex);return
    st.metric("Approximate local transect length",f"{length:.1f} km")
    line={"type":"Feature","geometry":{"type":"LineString","coordinates":[[sx,sy],[ex,ey]]},"properties":{"name":"Analysis transect"}}
    atlas(layers()+[dict(name="Transect centreline",features=[line],color="#ffc966")],rows)
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(9,3.5));ax.scatter([r["along_km"] for r in rows],[r["depth"] for r in rows],s=[max(10,12*r["mag"]) for r in rows],alpha=.7,color="#d07b42");ax.set(xlim=(0,length),xlabel="Distance along transect (km)",ylabel="Provider depth (km)");ax.invert_yaxis();ax.grid(alpha=.25);st.pyplot(fig);plt.close(fig)
    st.caption("Approximate surface projection of reported hypocentres; not a seismic velocity model, lithological cross-section or verified local fault model.")
    table(rows)
    st.download_button("Elevation profile CSV header",(ROOT/"data/tectonic_v10b/templates/elevation_profile.csv").read_bytes(),"elevation_profile.csv")
    f=st.file_uploader("Optional verified elevation profile along same transect",type=["csv"])
    if f:
        try:
            prof=analysis_tools.elevation_profile(f.getvalue(),length)
            st.line_chart(prof,x="distance_km",y="elevation_m");st.caption("Imported elevation in meters, source and datum must be checked separately; not aligned to provider hypocentre depth datum.")
        except Exception as ex:fail(ex)
def export_page():
    ev=choose_catalogue()
    if ev is None:ev=[]
    st.caption("Downloads the session's loaded GIS geometry and selected event catalogue with timestamped placemarks.")
    st.download_button("Download regional GIS + timeline KMZ",old_kml.kmz(exports.export(layers(),ev,"Session-selected GIS and event catalogue")), "regional_gis_timeline.kmz")
    p=ROOT/"google_earth/tectonic_v10b/live_timeline_network.kml"
    st.download_button("Download live local timeline NetworkLink",p.read_bytes(),p.name)
    st.code("python scripts/serve_tectonic_v10b.py",language="bash")
def dashboard():
    st.write({"PB2002 boundary layer":"Bundled V1.0A model","Karnataka reference districts":len(a.districts()),
              "NCS connector":"Configured (not authenticated here)" if os.getenv("TECTONIC_PRIVATE_CATALOG_ENABLED")=="1" and os.getenv("NCS_AUTHORIZED_CATALOG_URL") and os.getenv("NCS_AUTHORIZED_TOKEN") else "Not configured",
              "District polygon layer":"Imported" if "district" in state() else "Not imported",
              "Fault geometry":"Imported" if "fault" in state() else "Not imported",
              "Bedrock polygons":"Imported" if "geology" in state() else "Not imported",
              "Station status":"Metadata or authorized sample freshness only",
              "ShakeMap":"Actual MMI contours when provider supplies them"})
    st.caption("Session imports are temporary and never uploaded to GitHub. Reload/reconnect may clear them.")
    st.download_button("Export session layer manifest",json.dumps([{"kind":k,"name":r["name"],"provenance":r["provenance"],"feature_count":len(r["features"])} for k,r in state().items()],indent=2),"regional_layer_manifest.json","application/json")
    auto=st.checkbox("Refresh active session every five minutes",value=True)
    @st.fragment(run_every=300 if auto else None)
    def active():
        try:
            r=usgs(7,0);st.caption("USGS retrieval UTC "+r["retrieved"]);st.metric("Reported regional events · last 7 days",len(r["events"]));atlas(layers(),r["events"],timeline=True)
        except Exception as ex:fail(ex);atlas(layers())
    active()
def page(i):
    st.title(f"TECT{i:03d} · {TITLES[i-16]}")
    [gateway,district_layer,geology,history,stations,intensity,timeline,cross_section,export_page,dashboard][i-16]()

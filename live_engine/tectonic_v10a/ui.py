"""Streamlit pages and live single-screen explorer."""
import math
from datetime import datetime,timezone,timedelta
from collections import Counter
import streamlit as st
import streamlit.components.v1 as components
from . import engine as e
from . import kml, map_view

INDIA=(67,99,5,38); KARNATAKA=(73.5,79,11.3,18.6); SOUTH_ASIA=(55,105,0,40); WORLD=(-180,180,-75,85)
EXTENTS={"Global":WORLD,"South Asia":SOUTH_ASIA,"Karnataka and surroundings":KARNATAKA,"Himalayan belt":(72,98,25,37),"Andaman and Nicobar":(89,97,4,16),"Peninsular India":(67,89,7,25)}
TITLES=[
"Global PB2002 Atlas","Country and Offshore Regions","Indian Plate Boundaries","22 Indian Tectonic Regions","Himalayan Tectonic Monitoring","Andaman and Nicobar Subduction","Peninsular India Geology","All Karnataka Districts","Live Earthquake Overlay","Historical Earthquake Catalogue","Distance to PB2002 Boundary","Hypocentre Depth Cross-section","Regional Boundary Labels","Google Earth Exports","Integrated Live Tectonic Explorer"]
@st.cache_data(ttl=300,show_spinner=False)
def cached_catalogue(scope,days,minmag):return e.fetch_catalogue(scope,days,minmag)
@st.cache_data(show_spinner=False)
def coasts():
    result=[]
    for f in e.load("coastlines.geojson")["features"]:
        g=f["geometry"]; result.extend([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else [])
    return result
@st.cache_data(show_spinner=False)
def boundaries():return e.boundaries()
def labels(rows):return [dict(x,name=x.get("name",x.get("district",""))) for x in rows]
def atlas(lines,events=(),refs=(),extent=SOUTH_ASIA):
    components.html(map_view.render(lines,coasts(),events,labels(refs),extent),height=600,scrolling=True)
    st.caption("2D coordinate map · Natural Earth 1:110m coastlines, PB2002 model lines. Reference labels are points, not surveyed boundaries. No WebGL required.")
def table(rows,keys=None):
    st.dataframe([{k:v for k,v in x.items() if keys is None or k in keys} for x in rows],hide_index=True,use_container_width=True)
def boundary_table(lines):
    table(lines,("id","a","b","name","original","type","countries"))
def provenance():
    st.caption("PB2002 (Bird, 2003), GeoJSON conversion Hugo Ahlenius / fraxen, ODC-BY 1.0. Coastline Natural Earth, public domain. Catalogue from USGS; absence of a record does not imply absence of shaking.")
def export_button(lines,refs=(),districts=(),events=(),source="Static geological and geographic context; no live events"):
    st.download_button("Download Google Earth KMZ",kml.kmz(kml.export(lines,refs,districts,events,source)),"tectonic_selected.kmz","application/vnd.google-earth.kmz")
def get_live(scope,days,minmag):
    key=f"tectonic_result:{scope}:{days}:{minmag}"
    try:
        result=cached_catalogue(scope,days,minmag)
        st.session_state[key]=result
        status="Fetched provider catalogue (cached up to 5 minutes)"
    except Exception as exc:
        result=st.session_state.get(key)
        if result is None:
            st.error(f"USGS fetch unavailable: {type(exc).__name__}. No live data displayed. Retry later.")
            return None
        st.warning("Latest retrieval failed. Displaying a previous result for this exact query; it may be stale.")
        status="STALE previous result"
    st.caption(f'{status} · retrieved UTC {result["retrieved"]} · source USGS')
    if result.get("possibly_truncated"):st.warning("Catalogue may be truncated at provider limit; narrow dates or geographic scope.")
    return result
def summary(event):
    c=st.columns(4)
    for col,(name,value) in zip(c,[("Magnitude",f'{event["mag"]} {event["mag_type"] or ""}'),("Depth (km)",event["depth"]),("Latitude (°)",event["lat"]),("Longitude (°)",event["lon"])]):col.metric(name,str(value))
    utc=datetime.fromisoformat(event["time"]);ist=utc.astimezone(timezone(timedelta(hours=5,minutes=30)))
    st.write(event["title"])
    st.write(f"Origin UTC: {utc.isoformat()} · IST: {ist.isoformat()} · status: {event['status'] or 'Not provided'} · reported type: {event['event_type'] or 'Not provided'}")
    if event["url"]:st.link_button("Provider event details",event["url"])
def official_links(selected=None):
    st.markdown("**NCS official reference event**")
    st.caption("The supplied NCS Reviewed bulletin is a separate official record; it is not automatically matched to any selected USGS event. Links open the official service.")
    if selected:st.link_button(selected,e.NCS_LINKS[selected])
    else:
        for label,url in e.NCS_LINKS.items():st.link_button(label,url)
    st.link_button("National Centre for Seismology", "https://riseq.seismo.gov.in/")
def ncs_panel():
    event=e.load("ncs_reviewed_reference.json")
    st.markdown("**National Centre for Seismology (NCS) — source bulletin**")
    st.caption(event["provenance"])
    summary(event)
    selector=st.radio("NCS reference explorer",["Bulletin overview","Coordinate map","Nearby catalogue records","Report felt shaking","Official felt analysis"],horizontal=True)
    indian=[b for b in boundaries() if "IN" in (b["a"],b["b"])]
    if selector=="Bulletin overview":
        st.write("Source values are shown above. The official bulletin is the authority for any subsequent changes.")
        official_links("Event bulletin")
    elif selector=="Coordinate map":
        atlas(indian,[event],e.districts(),KARNATAKA)
        official_links("Official interactive map")
    elif selector=="Nearby catalogue records":
        radius=st.slider("Radius from NCS epicentre (km)",25,500,150,25)
        days=st.selectbox("USGS lookback (days)",[1,7,30,90],index=1)
        result=get_live("Karnataka and surroundings",days,0)
        if result is not None:
            st.caption("Live USGS catalogue within the rectangular regional query and chosen radius; no matching or merging with the NCS bulletin.")
            rows=e.nearby(result["events"],event["lat"],event["lon"],radius)
            table(rows,("title","time","lat","lon","mag","depth","distance_km"))
            atlas(indian,[event]+rows,e.districts(),KARNATAKA)
        official_links("Official nearby seismicity")
    elif selector=="Report felt shaking":
        st.info("No personal data are collected here. Open the official reporting form to submit first-hand observations.")
        official_links("Official felt report")
    else:
        st.info("NCS felt analysis is available at the official link. No local copy or estimates of its entries are provided.")
        official_links("Official felt analysis")
    export_button(indian,e.regions(),e.districts(),[event],event["provenance"])

def filtered_events(result):
    rows=result["events"]
    cols=st.columns(2)
    depths=cols[0].multiselect("Hypocentre depth",e.DEPTH+["Unknown"],default=e.DEPTH+["Unknown"])
    mags=cols[1].multiselect("Magnitude class",e.MAG+["Unknown"],default=e.MAG+["Unknown"])
    st.caption("Depth class cutoffs use continuous intervals: ≤30, (30,70], (70,150], (150,300], >300 km. Magnitude intervals use actual values, not rounded bins; magnitude type is provider-reported.")
    return [r for r in rows if e.depth_bin(r["depth"]) in depths and e.mag_bin(r["mag"]) in mags]
def live_panel(mode):
    # Widgets outside the fragment preserve selection when auto-refresh reruns only the fragment.
    c=st.columns(4)
    scope=c[0].selectbox("Catalogue area",list(e.BOUNDS),index=1)
    days=c[1].selectbox("Lookback (days)",[1,7,30,90,365],index=2 if mode=="historical" else 1)
    minmag=c[2].number_input("Minimum magnitude",min_value=-2.0,max_value=9.0,value=0.0,step=.5)
    auto=c[3].checkbox("Refresh every 5 minutes",value=mode!="historical")
    st.caption("Auto-refresh operates only while this Streamlit session is active. USGS catalogue coverage varies by region and magnitude. For Indian local reports consult NCS.")
    if st.button("Fetch fresh provider data"):cached_catalogue.clear()
    @st.fragment(run_every=300 if auto else None)
    def fragment():
        result=get_live(scope,days,minmag)
        if result is None:
            official_links()
            return
        rows=filtered_events(result)
        st.metric("Reported events matching filters",len(rows))
        if not rows:
            st.info("No matching events in this provider response; this is not proof that no events occurred.")
            atlas([b for b in boundaries() if "IN" in (b["a"],b["b"])],refs=e.regions(),extent=EXTENTS[scope])
            official_links()
            return
        ids={f'{r["time"]} | M {r["mag"]} | {r["title"]} [{r["id"]}]':r for r in rows}
        choice=st.selectbox("Select reported earthquake",list(ids))
        selected=ids[choice]
        # Original function grouping, distinct from the official service interface.
        view=st.radio("Explore selection",["Event facts","Map & coordinates","Nearby earthquakes","Felt report links","Felt summary"],horizontal=True,index=1 if mode=="live" else 0)
        if view=="Event facts":
            summary(selected);official_links("Event bulletin")
        elif view=="Map & coordinates":
            summary(selected)
            st.caption("Depth colors legend: red ≤30; amber 31–70; green 71–150; blue 151–300; violet >300 km. Circle size represents reported magnitude.")
            atlas(boundaries() if scope=="Global" else [b for b in boundaries() if "IN" in (b["a"],b["b"])],rows,e.regions(),EXTENTS[scope])
            official_links("Official interactive map")
        elif view=="Nearby earthquakes":
            radius=st.slider("Epicentral distance (km)",25,1500,300,25)
            local=e.nearby(rows,selected["lat"],selected["lon"],radius,selected["id"])
            st.caption(f"Nearby records are restricted to the selected catalogue window, area and filters. Great-circle surface distance from event {selected['id']}.")
            table(local,("time","title","lat","lon","mag","depth","distance_km","status"))
            official_links("Official nearby seismicity")
        elif view=="Felt report links":
            st.info("Submit experienced shaking directly to the official agencies. This app does not collect or forward personal information.")
            if selected["url"]:st.link_button("Open selected USGS event / felt report",selected["url"])
            official_links("Official felt report")
        else:
            st.write({"USGS felt count":selected["felt"],"USGS CDI":selected["cdi"],"USGS MMI":selected["mmi"]})
            st.caption("None means unavailable, not zero. Provider intensity estimates and felt reports are separate from magnitude. No NCS felt counts have been imported.")
            official_links("Official felt analysis")
        with st.expander("Catalogue records and export"):
            table(rows,("id","time","title","lat","lon","mag","mag_type","depth","event_type","status"))
            export_button([b for b in boundaries() if "IN" in (b["a"],b["b"])],e.regions(),e.districts(),rows,f'USGS retrieved {result["retrieved"]}; scope {scope}; last {days} days')
            import csv,io
            buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
            st.download_button("Download filtered CSV",buf.getvalue(),"tectonic_events.csv","text/csv")
    fragment()
def karnataka():
    rows=e.districts()
    st.metric("Districts included",len(rows))
    st.write("All listed Karnataka districts are within the Indian Plate in the PB2002-scale regional context. Districts are not independent tectonic plates.")
    st.caption("District references are approximate headquarters, not administrative polygons. Geology descriptions are broad teaching context; districts can span several bedrock units. Verify local geology against GSI mapping.")
    district=st.selectbox("Focus district",["All Karnataka"]+[r["district"] for r in rows])
    sel=rows if district=="All Karnataka" else [r for r in rows if r["district"]==district]
    extra=[dict(name="Sakleshpur (Hassan district)",lat=12.94,lon=75.78),dict(name="Bababudan hills",lat=13.42,lon=75.75)]
    atlas([b for b in boundaries() if "IN" in (b["a"],b["b"])],refs=sel+extra,extent=KARNATAKA)
    table(rows)
    st.link_button("Karnataka district portal","https://karnataka.s3waas.gov.in/")
    st.link_button("Geological Survey of India","https://www.gsi.gov.in/")
    export_button([],(),rows)
def static_page(i):
    lines=boundaries(); indian=[b for b in lines if "IN" in (b["a"],b["b"])]; regs=e.regions()
    if i==1:
        codes=sorted({c for b in lines for c in (b["a"],b["b"])})
        st.write(f"{len(codes)} plate codes · {len(lines)} mapped line records")
        plate=st.selectbox("Plate code",["All"]+codes,format_func=lambda c:f'{c} — {e.PLATES[c]}' if c in e.PLATES else c)
        chosen=lines if plate=="All" else [b for b in lines if plate in (b["a"],b["b"])]
        atlas(chosen,extent=WORLD);boundary_table(chosen)
    elif i==2:
        country=st.selectbox("Country or offshore region (Indian Plate contextual tags)",sorted({c for b in indian for c in b["countries"]}))
        chosen=[b for b in indian if country in b["countries"]]
        st.warning("Regional geographic association only; not a national-border clip or maritime jurisdiction determination. Worldwide plate-code browsing is available on TECT001.")
        atlas(chosen,refs=regs,extent=SOUTH_ASIA);boundary_table(chosen)
    elif i==3:
        st.write(f'{len(indian)} line records · {len(e.neighbours())} neighbouring plates')
        table([dict(code=c,plate=e.PLATES.get(c,c),records=n) for c,n in e.neighbours().items()])
        atlas(indian,refs=regs);boundary_table(indian)
    elif i in (4,5,6,7):
        subset=regs if i==4 else regs[:5] if i==5 else regs[5:7] if i==6 else regs[7:]
        st.caption("Proposed scientific monitoring catalogue, not an official geological province partition.")
        extent=INDIA if i in (4,7) else EXTENTS["Himalayan belt"] if i==5 else EXTENTS["Andaman and Nicobar"]
        atlas(indian,refs=subset,extent=extent);table(subset);export_button(indian,subset)
    elif i==8:karnataka()
    elif i==11:
        a,b=st.columns(2);lat=a.number_input("Latitude (°)",-90.,90.,12.926,format="%.4f");lon=b.number_input("Longitude (°)",-180.,180.,75.550,format="%.4f")
        selection=st.radio("Distance search",["Indian Plate only","Global"],horizontal=True)
        dist,line=e.nearest_boundary(lat,lon,indian if selection=="Indian Plate only" else lines)
        st.metric("Nearest modeled boundary (km)",f"{dist:.1f}")
        st.write(line["name"]);st.caption("Minimum spherical point-to-segment arc distance. Not distance from local faults, hypocentre or hazard estimate.")
        atlas([line],refs=[dict(name="Query point",lat=lat,lon=lon)],extent=SOUTH_ASIA if selection.startswith("Indian") else WORLD)
    elif i==12:
        scope=st.selectbox("Catalogue region",list(e.BOUNDS)[1:]);days=st.selectbox("Days",[7,30,90,365],index=2)
        result=get_live(scope,days,0)
        if result is not None:
            import matplotlib.pyplot as plt
            center=st.number_input("Centre latitude",min_value=-90.,max_value=90.,value=13.,step=.5)
            corridor=st.slider("Latitude half-width (degrees)",.1,10.,2.)
            events=[r for r in result["events"] if abs(r["lat"]-center)<=corridor]
            if not events:st.info("No records in this corridor.")
            else:
                fig,ax=plt.subplots(figsize=(10,4));ax.scatter([r["lon"] for r in events],[r["depth"] for r in events],s=[max(9,10*(r["mag"] or 1)) for r in events],c="#c17537",alpha=.7);ax.invert_yaxis();ax.set(xlabel="Longitude (°E)",ylabel="Reported depth (km)",title="East-west hypocentre depth projection");ax.grid(alpha=.25);st.pyplot(fig);plt.close(fig)
            st.caption("Catalogue hypocentres in latitude corridor; not a geological model, tomography, or proof of subduction.")
    elif i==13:
        atlas(indian,refs=regs);boundary_table(indian);table(regs)
    elif i==14:
        export_button(indian,regs,e.districts());st.download_button("Download local live NetworkLink KML",kml.network_link(),"live_network_link.kml","application/vnd.google-earth.kml+xml")
        st.code("python scripts/serve_tectonic.py",language="bash");st.caption("Run on your own computer, then open the network link in Google Earth Pro. The Streamlit cloud cannot serve your localhost.")
def page(i):
    st.title(f"TECT{i:03d} · {TITLES[i-1]}")
    if i in (9,10,15):
        if i==15:
            st.write("Dynamic regional earthquake and tectonic atlas")
            st.caption("One explorer with live catalogue filters, coordinates, event facts, nearby seismicity and official felt-report links.")
            section=st.radio("Atlas view",["Live earthquake explorer","NCS reviewed event","22 Indian regions","Karnataka districts","Data status"],horizontal=True)
            if section=="NCS reviewed event":ncs_panel()
            elif section=="22 Indian regions":static_page(4)
            elif section=="Karnataka districts":karnataka()
            elif section=="Data status":
                st.write({"PB2002 records":len(boundaries()),"Indian Plate records":len(e.select_boundaries("IN")),"India regions":len(e.regions()),"Karnataka districts":len(e.districts()),"Live provider":"USGS, retrieval on demand","NCS":"Verified fixed bulletin and official links; no API ingestion"})
                official_links()
            else:live_panel("live")
        else:live_panel("historical" if i==10 else "live")
    else:static_page(i)
    provenance()

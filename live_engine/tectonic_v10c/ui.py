"""TECTONIC-V1.0C Streamlit research UI."""
from datetime import datetime,timezone,timedelta,date
import hashlib,json
import streamlit as st
from live_engine.tectonic_v10a import engine as a,kml
from live_engine.tectonic_v10b import ui as b
from live_engine.seismic_v10l import terrain
from . import catalogue,deformation as d,evidence,layers,exports
TITLES=["Sentinel-1 SAR Catalogue","InSAR LOS Displacement","GNSS Crustal Deformation","Regional Horizontal Strain","Regional Elevation Model","Fault and Earthquake Proximity","Historical Geological Timeline","Reservoir Seismicity Research","Mining and Seismic Evidence","Integrated Regional Deformation Monitor"]
ROOT=a.ROOT
@st.cache_data(ttl=3600,show_spinner=False)
def collections(kind):return catalogue.collections(kind)
@st.cache_data(ttl=900,show_spinner=False)
def search(c,bbox,start,end):return catalogue.search(c,bbox,start,end)
def state():return st.session_state.setdefault("tectonic_v10c",{})
def template(name):
    p=ROOT/"data/tectonic_v10c/templates"/(name+".csv")
    st.download_button("Download "+name+" CSV header",p.read_bytes(),p.name,"text/csv",key="template_"+name)
def upload(key,label,parser):
    template(key);source=st.text_input("Dataset reference / frame / processing method",key=key+"source")
    file=st.file_uploader(label,type=["csv"],key=key+"file")
    checked=st.checkbox("I have permission to use this dataset",key=key+"perm")
    if st.button("Validate and import",key=key+"import"):
        if not (file and checked and source.strip()):st.warning("Provide a source, CSV and permission.")
        else:
            try:
                raw=file.getvalue();rows=parser(raw)
                state()[key]={"data":rows,"provenance":f"Operator-supplied | {source[:500]} | SHA256 {hashlib.sha256(raw).hexdigest()}"}
                st.success("Imported and structurally validated. Source not independently authenticated.")
            except Exception as ex:b.fail(ex)
    result=state().get(key)
    if result:st.caption(result["provenance"])
    return result
def save_layers(key,ls):state()[key+"_layers"]=ls
def export_button(ls,history=(),key="generic"):
    st.download_button("Download Google Earth KMZ",kml.kmz(exports.export(ls,history)),f"tectonic_v10c_{key}.kmz","application/vnd.google-earth.kmz",key="export_"+key)
def view(ls,events=None,extent=(73,79,11,19)):
    b.atlas(ls,events,extent=extent)
def stac_panel(kind):
    st.link_button("Copernicus Data Space Ecosystem","https://dataspace.copernicus.eu/")
    st.link_button("STAC API documentation","https://documentation.dataspace.copernicus.eu/APIs/STAC.html")
    st.caption("Live metadata search; product availability is not a derived displacement measurement. No automatic raster download, authentication or interferogram processing.")
    if st.button("Discover current "+kind+" collections",key="discover_"+kind):
        try:state()[kind+"_collections"]=collections(kind)
        except Exception as ex:b.fail(ex)
    cs=state().get(kind+"_collections",[])
    if not cs:st.info("Discover collections first.");return
    choose=st.selectbox("Provider collection",cs,format_func=lambda r:f'{r["id"]} — {r["title"]}',key=kind+"collection")
    today=datetime.now(timezone.utc).date()
    if kind=="sar":
        c1,c2=st.columns(2);start=c1.date_input("First day UTC",today-timedelta(days=30));end=c2.date_input("Last day UTC",today)
    else:start=end=None
    if st.button("Search Karnataka regional bounding rectangle",key=kind+"search"):
        try:state()[kind+"_result"]=search(choose["id"],(73,11,79,19),str(start) if start else None,str(end) if end else None)
        except Exception as ex:b.fail(ex)
    r=state().get(kind+"_result")
    if r:
        st.caption(f'Selected result collection: {r["collection"]} · retrieved {r["retrieved"]} UTC · first provider page only')
        if r["more"]:st.warning("Additional results available; narrow time range.")
        st.dataframe(r["rows"],hide_index=True)
        if r["features"]:
            ls=[dict(name="STAC product footprints",features=r["features"],color="#67cba4",provenance="CDSE public catalogue response "+r["retrieved"])]
            view(ls);export_button(ls,key="stac_"+kind)
def sar():stac_panel("sar")
def insar():
    sign=st.radio("LOS sign convention used by your processed product",["Positive toward sensor","Positive away from sensor"],horizontal=True)
    st.warning("Use co-registered, unwrapped and corrected displacement results from an authorized processing chain. LOS is not vertical displacement. No raw SLC pair is processed by this page.")
    r=upload("insar","Processed LOS sample CSV",d.insar)
    if not r:return
    pairs=sorted({(v["start_utc"],v["end_utc"]) for v in r["data"]})
    pair=st.selectbox("Acquisition interval",pairs,format_func=lambda p:p[0]+" to "+p[1])
    threshold=st.slider("Minimum coherence (when provided)",0.,1.,.3,.05)
    rows=[v for v in r["data"] if (v["start_utc"],v["end_utc"])==pair and (v["coherence"] is None or v["coherence"]>=threshold)]
    st.caption("Missing coherence retained as unknown. Sign is user-declared, not inferred. Map displays deterministic sample up to 5,000 points; table retains all.")
    st.metric("Selected displacement samples",len(rows))
    if rows:
        st.write({"min_LOS_mm":min(v["los_mm"] for v in rows),"max_LOS_mm":max(v["los_mm"] for v in rows)})
        ls=layers.los_layers(rows,r["provenance"]+" | "+sign);view(ls);save_layers("insar",ls);export_button(ls,key="insar")
        st.dataframe(rows,hide_index=True)
    else:save_layers("insar",[])
def gnss():
    st.caption("Station displacement must be relative to a consistent geodetic reference frame. Provide ENU millimetres and UTC time.")
    r=upload("gnss","GNSS ENU epochs",d.gnss)
    if not r:return
    vel,skipped=d.velocities(r["data"])
    st.caption("OLS trend in mm/year, at least 3 epochs and 90 days. Formal standard errors assume independent residuals; not a geodetic uncertainty model.")
    if skipped:st.warning("Insufficient coverage: "+", ".join(skipped))
    state()["velocities"]={"data":vel,"provenance":r["provenance"]}
    st.dataframe(vel,hide_index=True)
    name=st.selectbox("Station",sorted({v["station"] for v in r["data"]}))
    rows=[v for v in r["data"] if v["station"]==name]
    st.line_chart(rows,x="time_utc",y=["east_mm","north_mm","up_mm"])
    ls=layers.gnss_layers(vel,r["provenance"],1.)
    save_layers("gnss",ls);view(ls);export_button(ls,key="gnss")
def strain():
    st.caption("Fit a single local affine horizontal velocity field. Symmetric velocity gradient is strain; antisymmetric component is rotation. Requires appropriate common frame and spatially distributed stations.")
    r=state().get("velocities")
    if not r:st.info("First load GNSS measurements on page 362.");return
    options=[v["station"] for v in r["data"]]
    names=st.multiselect("Stations",options,default=options)
    vel=[v for v in r["data"] if v["station"] in names]
    try:
        result=d.strain(vel);state()["strain_result"]=result;st.write(result)
        st.caption("Units: microstrain/year (dimensionless × 10⁻⁶/yr), rotation microrad/year; residual is mm/year. No strain prediction or stress estimation.")
        view(layers.gnss_layers(vel,r["provenance"]))
    except Exception as ex:b.fail(ex)
def elevation():
    mode=st.radio("Terrain source",["Bundled NOAA ETOPO regional archive","Imported regular elevation grid","Copernicus DEM metadata"],horizontal=True)
    if mode=="Copernicus DEM metadata":stac_panel("dem");return
    if mode.startswith("Bundled"):
        try:y,x,z,meta=terrain.load_terrain()
        except Exception as ex:b.fail(ex);return
        st.caption(f'{meta["provider"]} · sampled {meta["sample_spacing_deg"]}° · archived, not live. Coverage only 11.5–15.5°N, 73.5–78.5°E; not all Karnataka. Includes ocean bathymetry.')
        st.link_button("NOAA ETOPO model", "https://www.ncei.noaa.gov/products/etopo-global-relief-model")
    else:
        r=upload("dem","Complete regular elevation CSV",d.dem_grid)
        if not r:return
        y,x,z=r["data"];st.caption("Operator-supplied elevations. Check vertical datum, source and units; no geological lithology information inferred.")
    stats=d.terrain_statistics(y,x,z);st.write(stats)
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(9,5));m=ax.pcolormesh(x,y,z,shading="auto",cmap="terrain");fig.colorbar(m,ax=ax,label="Elevation (m)");ax.set(xlabel="Longitude °E",ylabel="Latitude °N",title="Terrain relief (not geology)");st.pyplot(fig);plt.close(fig)
    iy=st.slider("Latitude sample index",0,len(y)-1,len(y)//2)
    st.caption(f"Latitude {y[iy]:.5f}° · east–west grid row")
    st.line_chart([{"longitude":float(lon),"elevation_m":float(v)} for lon,v in zip(x,z[iy])],x="longitude",y="elevation_m")
    rr=[dict(lat=float(yy),lon=float(xx),elevation_m=float(z[i,j])) for i,yy in enumerate(y) for j,xx in enumerate(x)]
    rr=rr[::max(1,(len(rr)+4999)//5000)]
    ls=[d.points_layer(rr,"Terrain sampled elevation markers",["elevation_m"],"#78b781","NOAA ETOPO regional archive" if mode.startswith("Bundled") else r["provenance"])]
    export_button(ls,key="elevation")
def fault():
    st.caption("Minimum spherical map distance from reported epicentres to user-imported geological linework; not hypocentre distance and not causal identification.")
    layer=b.state().get("fault")
    if not layer:st.info("Import authorized local fault geometry on page 352 first.");return
    events=b.choose_catalogue()
    if events is None:return
    try:rows=evidence.fault_distance(events,layer);st.dataframe(rows,hide_index=True);view([layer],rows)
    except Exception as ex:b.fail(ex)
def historic():
    st.caption("Import documented calendar-dated geological/seismic records. Not geological-age dating, and no invented historic events are supplied.")
    r=upload("historical","Dated historical records",evidence.historical)
    if not r:return
    rows=r["data"];n=st.slider("Records through timeline",1,len(rows),len(rows)) if len(rows)>1 else 1
    shown=rows[:n];st.caption(shown[-1]["time"])
    ls=[d.points_layer(shown,"Dated historical records",["id","title","time","category","reference"],"#e7a264",r["provenance"])]
    view(ls);st.dataframe(shown,hide_index=True);save_layers("historical",ls);export_button([],shown,key="historical")
def window_panel(ev,lat,lon,center):
    st.caption("Equal-duration catalogue windows before/after a recorded observation. Counts only; no inference that the observation caused an event.")
    c1,c2=st.columns(2)
    days=c1.slider("Days per window",1,90,7);radius=c2.slider("Epicentral radius in km",1,500,50)
    ca=st.text_input("Declared catalogue coverage start (ISO 8601 with timezone)",key="cov_start")
    cb=st.text_input("Declared catalogue coverage end (ISO 8601 with timezone)",key="cov_end")
    if st.button("Compare covered windows"):
        try:
            result=evidence.equal_windows(ev,lat,lon,center,days,radius,ca,cb)
            st.write({k:v for k,v in result.items() if k not in ("before","after")})
            st.caption("Catalogue coverage is operator-declared. Detection completeness and reporting thresholds may differ; equal counts do not establish causal attribution.")
            st.bar_chart([{"window":"Before","count":result["before_count"]},{"window":"After","count":result["after_count"]}],x="window",y="count")
        except Exception as ex:b.fail(ex)
def reservoir():
    st.caption("Research comparison only. Water-level changes and earthquake occurrence are not sufficient evidence of reservoir-induced seismicity.")
    r=upload("reservoir","Authorized reservoir water-level records",evidence.water_levels)
    if not r:return
    site=st.selectbox("Site ID",sorted({v["site_id"] for v in r["data"]}))
    rr=[v for v in r["data"] if v["site_id"]==site];st.line_chart(rr,x="time",y="water_level_m")
    center=st.selectbox("Observation UTC",[v["time"] for v in rr])
    c1,c2=st.columns(2);lat=c1.number_input("Authorized site latitude",11.,19.,13.);lon=c2.number_input("Authorized site longitude",73.,79.,75.)
    ev=b.choose_catalogue()
    if ev is not None:window_panel(ev,lat,lon,center)
def mining():
    st.caption("Authorized historical evidence records only. No automatic mining/blast attribution, operational targeting or inferred cause.")
    r=upload("evidence","Documented observation records",evidence.observation_records)
    if not r:return
    row=st.selectbox("Observation record",r["data"],format_func=lambda x:x["id"]+" · "+x["time"])
    st.write(row)
    ev=b.choose_catalogue()
    if ev is not None:window_panel(ev,row["lat"],row["lon"],row["time"])
def integrated():
    st.write({"SAR catalogue":"Metadata discovery available","LOS import":"Loaded" if "insar" in state() else "Not loaded","GNSS import":"Loaded" if "gnss" in state() else "Not loaded","Strain analysis":"Computed" if "strain_result" in state() else "Not computed","GSI fault geometry":"Imported" if b.state().get("fault") else "Not imported","Elevation":"Bundled limited NOAA archive available"})
    ls=[l for k,v in state().items() if k.endswith("_layers") for l in v]
    st.caption("Session data is temporary and operator-authorized. Imported geodetic data are not continuously measured by this app.")
    auto=st.checkbox("Refresh reported-event catalogue every five minutes",True)
    @st.fragment(run_every=300 if auto else None)
    def active():
        try:r=b.usgs(7,0);st.caption("USGS retrieved "+r["retrieved"]+" UTC");view(b.layers()+ls,r["events"])
        except Exception as ex:b.fail(ex);view(b.layers()+ls)
    active()
    export_button(b.layers()+ls,key="integrated")
def page(i):
    st.title(f"TECT{i:03d} · {TITLES[i-26]}")
    [sar,insar,gnss,strain,elevation,fault,historic,reservoir,mining,integrated][i-26]()

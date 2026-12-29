"""CH001–CH012 Streamlit UI. Data acquisition, provenance and scenario outputs kept distinct."""
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import hashlib,io,json
import numpy as np
import pandas as pd
import streamlit as st
from matplotlib.collections import LineCollection
import matplotlib.pyplot as plt
from . import providers as p,gis,models,imerg,exports
from live_engine.coastal_v10a import kml
from live_engine.coastal_v10b import engine as b,graphics as g
D=p.DATA
NAMES={401:"Global River Discharge Monitoring",402:"Indian River Basin Digital Twin",403:"Karnataka River Systems",404:"Dam and Reservoir GIS Atlas",405:"Reservoir Water Level Monitoring",406:"GloFAS Flood Forecasting",407:"NASA IMERG Numerical Rainfall Grids",408:"Rainfall Runoff Simulation",409:"Satellite Flood Extent Analysis",410:"Western Ghats Watershed Monitoring",411:"Coastal Storm Surge Model Integration",412:"Integrated Coastal Disaster Monitoring"}
def head(n,note):
    st.title(NAMES[n]);st.caption(f"COASTAL-V1.0C · CH{n-400:03d} · Global Earth Digital Twin")
    st.info(note)
def show(fig):st.pyplot(fig);plt.close(fig)
def dl(name,raw):st.download_button("Download "+name,raw,file_name=name,mime="application/vnd.google-earth.kmz" if name.endswith(".kmz") else "text/csv")
def csv(name,df):dl(name,df.to_csv(index=False).encode())
def template(n):dl(n,(D/n).read_bytes())
def ext(default="India"):return gis.EXTENTS[st.selectbox("Map extent",list(gis.EXTENTS),index=list(gis.EXTENTS).index(default))]
def site(default):return st.selectbox("Approximate geographic reference",list(p.SITES),index=list(p.SITES).index(default))
def request(key,fn,label="Fetch provider data"):
    if st.button(label,key="fetch_"+key):
        try:
            with st.spinner("Requesting source data…"):st.session_state[key]=fn()
        except Exception as e:st.error("Provider unavailable / invalid response: "+str(e))
    if key in st.session_state:st.caption("Session result; check retrieval and valid dates.")
    return st.session_state.get(key)
@st.cache_data(ttl=900,show_spinner=False)
def get_discharge(points,days,past,ensemble):return p.discharge(points,days,past,ensemble)
@st.cache_data(ttl=86400,show_spinner=False)
def get_basins(level):return p.basin_source(level)
@st.cache_data(ttl=900,show_spinner=False)
def get_rain(points,start,end):return p.archive_rain(points,start,end)
@st.cache_data(ttl=900,show_spinner=False)
def get_rise(start,end):return p.rise(start,end)
@st.cache_data(show_spinner=False)
def geo(name):return gis.load_layer(name)
def hydro_obj(name,sites,ensemble=False,days=7,past=7):
    mode=st.radio("Data mode",["Saved provider snapshot","Fetch live / current provider"],horizontal=True)
    if mode.startswith("Saved"):
        obj,category=p.snapshot(name);st.caption(category+" • retrieved "+obj["retrieved"]);return obj
    points=tuple((n,*p.SITES[n]) for n in sites)
    return request(f"{name}_{points}_{days}_{past}",lambda:get_discharge(points,days,past,ensemble))
def flow(n=401):
    head(n,"GloFAS model grid discharge, not river-gauge observations. Nearby selected cells may represent another channel or small tributary. A low/zero value is not evidence of safety.")
    ensemble=n==406
    names=st.multiselect("Requested reference locations",list(p.SITES),default=["Ganga near Varanasi"] if ensemble else p.DEFAULT,max_selections=8)
    days=st.slider("Forecast days",1,14,7)
    past=0 if ensemble else st.slider("Past days",0,14,7)
    if not names:st.warning("Select locations.");return
    r=hydro_obj("ensemble" if ensemble else "discharge",names,ensemble,days,past)
    if not r:return
    df=p.rows(r);st.caption(f"Returned grid samples: {len(df)} rows • retrieved {r['retrieved']} • {r['source']}")
    st.caption("Saved snapshot retains its original locations and dates; selectors apply only to a new fetch.")
    chosen=st.selectbox("Returned series",list(df.site.unique()))
    row=df[df.site==chosen].copy();columns=["river_discharge"]+([v for v in p.ENSEMBLE[1:] if v in row] if ensemble else [])
    st.line_chart(row,x="valid_utc",y=columns);st.dataframe(row,hide_index=True)
    mm=df.groupby("site",sort=False).first().reset_index();fig,ax=g.map_base(gis.EXTENTS["World"],"Actual returned model cell positions")
    ax.scatter(mm.grid_lon,mm.grid_lat,c="#d66b22",s=35);show(fig)
    csv("modeled_discharge.csv",df);dl("modeled_discharge.kmz",exports.samples(df,"GloFAS model samples","river_discharge","m³/s","Open-Meteo; modeled not observed; retrieved "+r["retrieved"],lat="grid_lat",lon="grid_lon",stamp="valid_utc",label="site"))
    if ensemble:st.caption("p25/p75 show the interquartile ensemble spread, not a flood probability, return period or confidence in the selected channel.")
def basin(n=402):
    head(n,"HydroBASINS Asian hierarchical catchment polygons, not official Indian administrative or CGWB/CWC named basin boundaries. Select by approximate geographic point; do not assign a basin name without source verification.")
    name=site("Netravati near Mangaluru" if n==410 else "Ganga near Varanasi");lat,lon=p.SITES[name]
    st.link_button("HydroBASINS terms and datasets","https://www.hydrosheds.org/products/hydrobasins")
    level=st.selectbox("Pfafstetter level",[3,6]);agree=st.checkbox("I have reviewed the source licence for this use")
    up=st.file_uploader("Or authorized basin GeoJSON",type=["geojson","json"])
    r=None
    if up:r=(b.geometries(up.getvalue()),"User supplied polygons")
    elif agree:r=request(f"basins_{level}",lambda:get_basins(level))
    if r:
        features,source=r;found=gis.basin_membership(features,lat,lon);st.write("Matching polygon(s):",len(found))
        if found:
            st.dataframe([prop for prop,_ in found],hide_index=True);fig,ax=g.map_base(gis.EXTENTS["India"] if n==402 else gis.EXTENTS["Western Ghats"],"Matched provider basin features",True)
            g.polygons(ax,found);ax.scatter(lon,lat,c="#d66b22");show(fig)
            dl("selected_basins.kmz",exports.polygon_kmz(found,"Selected watershed polygons",source+" • Lehner & Grill (2013); user must comply with provider terms"))
        else:st.warning("No polygon covers reference point.")
    else:
        fig,ax=g.map_base(gis.EXTENTS["India"] if n==402 else gis.EXTENTS["Western Ghats"],"Regional rivers and reference point");ax.add_collection(LineCollection(gis.lines(geo("rivers"),gis.EXTENTS["India"]),colors="#246f9f",linewidths=.9));ax.scatter(lon,lat,c="#d66b22");show(fig)
    if n==410:
        st.subheader("Western Ghats historical rainfall samples")
        st.caption("Independent ERA5 modeled daily point precipitation; not aggregate watershed rainfall.")
        mode=st.radio("Rainfall source",["Saved archive","Fetch historical date range"])
        if mode=="Saved archive":
            try:rr,cat=p.snapshot("rainfall");st.caption(cat)
            except ValueError as e:st.info(str(e));rr=None
        else:
            a=st.date_input("Start (UTC)",date(2025,7,1));z=st.date_input("End (UTC)",date(2025,7,7));points=tuple((x,*p.SITES[x]) for x in ["Netravati near Mangaluru","Kali near Karwar","Sharavathi near Honnavar","Cauvery near Srirangapatna"])
            rr=request(f"rain_{a}_{z}",lambda:get_rain(points,str(a),str(z)))
        if rr:
            df=p.rows(rr);st.caption("Retrieved "+rr["retrieved"]);st.line_chart(df.pivot(index="valid_utc",columns="site",values="precipitation_sum"));st.dataframe(df.groupby("site").precipitation_sum.sum(min_count=1).rename("supplied daily sum (mm)"));csv("western_ghats_rain_samples.csv",df)
            dl("western_ghats_rain.kmz",exports.samples(df,"ERA5 point rainfall","precipitation_sum","mm/day","ERA5 Open-Meteo; not basin average",lat="grid_lat",lon="grid_lon",stamp="valid_utc",label="site"))
def rivers():
    head(403,"Natural Earth generalized 1:10m river and reservoir features. Site markers are geographic reference locations, not gauge or dam positions.")
    extent=ext("Karnataka");f=geo("rivers");l=gis.lines(f,extent);reservoirs=gis.select_geo(geo("reservoirs"),extent)
    fig,ax=g.map_base(extent,"Karnataka and regional hydrography")
    ax.add_collection(LineCollection(l,colors="#277cab",linewidths=1));g.polygons(ax,reservoirs,"#5da6ce")
    for name in p.KARNATAKA:
        y,x=p.SITES[name];ax.scatter(x,y,s=18,c="#bd6424")
    st.metric("Intersecting river / lake-centerline segments",len(l));show(fig)
    st.dataframe([{"reference":n,"lat":p.SITES[n][0],"lon":p.SITES[n][1]} for n in p.KARNATAKA],hide_index=True)
    dl("regional_river_network.kmz",exports.river_lines(f,extent))
def dams():
    head(404,"Natural Earth reservoir polygons and dam-name attributes are generalized—not exact dam locations or a complete global registry. Import authorized Global Dam Watch / national dam point tables separately.")
    extent=ext("World");f=gis.select_geo(geo("reservoirs"),extent);fig,ax=g.map_base(extent,"Reservoir polygon atlas");g.polygons(ax,f)
    st.metric("Reservoir features intersecting view",len(f));st.caption("Named dams are attributes of reservoir polygons, not surveyed point coordinates.")
    up=st.file_uploader("Optional dam points CSV (normalized GDW or official registry)",type="csv");template("dam_points_template.csv")
    if up:
        df=models.dam_points(up.getvalue());ax.scatter(df.lon,df.lat,s=15,c="#c86739");st.dataframe(df,hide_index=True)
        dl("imported_dam_points.kmz",kml.kmz([dict(lat=r.lat,lon=r.lon,label=r.name,detail=r.source) for r in df.itertuples()],title="Authorized imported dam points",include_coast=False))
    show(fig);st.dataframe([{"name":a.get("name"),"dam_name":a.get("dam_name"),"reference_lat":z.representative_point().y,"reference_lon":z.representative_point().x} for a,z in f],hide_index=True)
    if f:dl("reservoir_atlas.kmz",exports.polygon_kmz(f,"Natural Earth reservoirs","Natural Earth public-domain, 1:10m generalized reservoir polygons"))
    st.link_button("Download Global Dam Watch dataset","https://doi.org/10.6084/m9.figshare.25988293.v1")
def reservoirs():
    head(405,"Separate provider observations from model output. Indian CWC/India-WRIS observations require an authorized file; no Indian reservoir levels are fabricated.")
    mode=st.radio("Source",["Bundled published historical table","US Bureau of Reclamation RISE (item 508)","Import authorized observations"])
    if mode.startswith("Bundled"):
        df=pd.read_csv(D/"archive/lake_powell_monthly_2025.csv");st.caption("US Bureau of Reclamation historical table, Lake Powell; monthly date labels in provider time; feet; provisional, datum not specified in table.")
        st.line_chart(df,x="provider_date",y="elevation_ft");st.dataframe(df);csv("lake_powell_monthly_2025.csv",df)
        f=df.assign(lat=36.94,lon=-111.48);dl("lake_powell_archive.kmz",exports.samples(f,"Lake Powell published monthly table","elevation_ft","ft","US Bureau of Reclamation provisional data; approximate reference location; date label not UTC gauge timestamp; datum unspecified",stamp="provider_date"))
    elif mode.startswith("US Bureau"):
        a=st.date_input("Date after",date(2025,8,1));z=st.date_input("Date before",date(2025,8,8));r=request(f"rise_{a}_{z}",lambda:get_rise(a,z))
        if r:
            df,url=r;st.caption(url+" • provider date/elevation ft; check datum");st.line_chart(df,x="provider_time",y="elevation_ft");csv("rise_observations.csv",df)
    else:
        template("reservoir_observations_template.csv");up=st.file_uploader("Reservoir level or storage observations",type="csv")
        if up:
            df=models.reservoir(up.getvalue());st.dataframe(df);key=st.selectbox("Site and datum",list(df.groupby(["site","datum"]).groups))
            f=df[(df.site==key[0])&(df.datum==key[1])];st.line_chart(f,x="time_utc",y="level_m")
            if "storage_pct" in f:st.line_chart(f,x="time_utc",y="storage_pct")
            csv("reservoir_observations.csv",df);dl("reservoir_levels.kmz",exports.samples(f,"Imported observations","level_m","m","User supplied source/datum: "+str(key),stamp="time_utc",label="site"))
    st.link_button("India-WRIS","https://indiawris.gov.in/wris/")
    st.link_button("RISE item 508","https://data.usbr.gov/catalog/2362/item/508")
def numeric():
    head(407,"Read authorized numeric NASA IMERG HDF5/NetCDF4 arrays or normalized CSV. No imagery-color conversion. Source units, accumulation/rate semantics and time must remain explicit.")
    st.link_button("NASA Earthdata Search","https://search.earthdata.nasa.gov/search?q=GPM_3IMERGDF")
    mode=st.radio("File format",["HDF5 / NetCDF4","Normalized numerical CSV"]);up=st.file_uploader("Authorized numeric precipitation file",type=["h5","hdf5","hdf","nc","nc4"] if mode.startswith("HDF5") else ["csv"])
    source=st.text_input("Product/version and provider valid time (UTC)")
    extent=ext("India")
    if not up:return
    if not source.strip():st.warning("Enter product and valid time.");return
    raw=up.getvalue();units=None
    if mode.startswith("HDF5"):
        inventory=imerg.dataset_inventory(raw);st.dataframe(inventory,hide_index=True);paths=[x["path"] for x in inventory]
        if not paths:return
        def pick(label,token):
            choices=[i for i,v in enumerate(paths) if v.split("/")[-1].lower()==token]
            return st.selectbox(label,paths,index=choices[0] if choices else 0)
        la=pick("Latitude coordinate","lat");lo=pick("Longitude coordinate","lon");val=pick("Precipitation dataset","precipitation")
        order=st.selectbox("Explicit data axis order",["time,lon,lat","time,lat,lon","lon,lat","lat,lon"])
        ti=st.number_input("Time index",0,100000,0);stride=st.slider("Spatial stride",1,20,2);over=st.text_input("Units only if missing in file")
        if not st.button("Extract numeric samples"):return
        df,units=imerg.parse(raw,la,lo,val,order,ti,extent,stride,over)
    else:
        units=st.text_input("Verified source units, e.g. mm/day or mm/h")
        if not units.strip():return
        df=b.numeric_csv(raw,"precipitation")
        if (df.precipitation.dropna()<0).any():raise ValueError("Negative rainfall values; use explicit missing values")
        w,s,e,n=extent;df=df[df.lon.between(w,e)&df.lat.between(s,n)]
        if df.empty:raise ValueError("No samples inside extent")
    st.metric("Valid cells",int(df.precipitation.notna().sum()));st.caption(source+" • units "+units+" • sample values only")
    show(g.scalar(extent,df,"precipitation","Numeric precipitation samples",units,"Blues"));csv("numeric_precipitation.csv",df)
    if 0<df.precipitation.notna().sum()<=50000:dl("precipitation.kmz",exports.samples(df,"Imported numerical precipitation","precipitation",units,source))
def runoff():
    head(408,"Uncalibrated teaching model: soil bucket plus linear routing store, daily water balance. Not a forecast, flood threshold, reservoir release plan or emergency tool.")
    mode=st.radio("Rainfall input",["Clearly labeled synthetic example","Upload daily rainfall CSV"]);template("daily_rainfall_template.csv")
    if mode.startswith("Clearly"):r=np.array([0.,15.,40.,80.,55.,10.,0.,0.,0.]);st.caption("SYNTHETIC TEST SCENARIO, not measured rainfall")
    else:
        up=st.file_uploader("Consecutive daily rainfall CSV",type="csv");source=st.text_input("Rainfall source and period")
        if not up or not source.strip():return
        r=models.rainfall(up.getvalue()).rain_mm.to_numpy();st.caption("Imported input: "+source)
    a=st.number_input("Catchment area (km²)",min_value=.01,max_value=1e6,value=250.)
    c=st.number_input("Soil capacity (mm)",min_value=1.,max_value=2000.,value=80.)
    initial=st.slider("Initial soil storage fraction",0.,1.,.6)
    ev=st.number_input("Potential daily evapotranspiration (mm/day)",0.,50.,3.)
    tau=st.number_input("Routing time constant (days)",.05,100.,2.)
    df=models.simulate(r,a,c,c*initial,ev,tau);st.metric("Maximum mass balance residual (mm)",f"{df.balance_error_mm.abs().max():.3g}")
    st.line_chart(df,x="day",y="discharge_m3s");st.dataframe(df,hide_index=True);csv("reference_runoff_scenario.csv",df)
    st.caption("Optional geographic reference for scenario KMZ only; no geospatial simulation.")
    reference=site("Netravati near Mangaluru");y,x=p.SITES[reference]
    f=df.assign(lat=y,lon=x,scenario_day=df.day.map(lambda v:f"Scenario day {v}"))
    dl("reference_runoff_scenario.kmz",exports.samples(f,"Uncalibrated teaching scenario","discharge_m3s","m³/s","Synthetic or user-driven reference runoff; not a forecast; marker is user-selected geographic context",label="scenario_day"))
def flood_extent():
    head(409,"Satellite flood imagery is a rendered observation product; cloud/coverage and classification limitations apply. Quantitative polygon change uses authorized, compatible WGS84 polygons only.")
    from PIL import Image
    image=(p.ROOT/"data/coastal_v10b/flood_2025-08-15.png").read_bytes()
    fig,ax=g.map_base((65,5,100,30),"NASA VIIRS 3-day flood archive • 2025-08-15")
    ax.imshow(Image.open(io.BytesIO(image)),extent=(65,100,5,30),origin="upper",zorder=0);show(fig)
    st.image(str(p.ROOT/"data/coastal_v10b/flood_legend.png"),caption="NASA GIBS source legend")
    st.link_button("NASA Worldview","https://worldview.earthdata.nasa.gov/")
    st.subheader("Compare before / after inundation polygons")
    a=st.file_uploader("Before GeoJSON",type=["geojson","json"]);z=st.file_uploader("After GeoJSON",type=["geojson","json"])
    src=st.text_input("Both sources, dates, common coverage and classification method")
    if a and z and src.strip():
        x=gis.flood_polygon(a.getvalue());y=gis.flood_polygon(z.getvalue());result=gis.compare(x,y)
        st.caption("Approximate geometry area in km²; differences may reflect coverage/classification rather than water change.")
        st.json(result)
        bounds=x.union(y).bounds;fig,ax=g.map_base(bounds,"Imported before and after extents");g.polygons(ax,gis.polygons_of(x),"#e2a46c");g.polygons(ax,gis.polygons_of(y),"#206eaa");show(fig)
        dl("flood_after_extent.kmz",exports.polygon_kmz(gis.polygons_of(y),"Imported inundation after extent",src))
def surge():
    head(411,"Integrate externally produced surge residual and astronomical tide. Only combine compatible datum/reference and co-located times. This is a point still-water arithmetic estimate, not a coupled surge forecast or inundation model.")
    try:
        r,cat=p.snapshot("surge");d=p.rows(r);st.caption(cat+" • separate modeled combined sea level relative to MSL, not surge-only • "+r["retrieved"]);st.line_chart(d,x="valid_utc",y="sea_level_height_msl")
    except ValueError as e:st.info(str(e))
    template("tide_surge_template.csv")
    st.link_button("Copernicus GTSM reanalysis and climate projection dataset","https://cds.climate.copernicus.eu/datasets/sis-water-level-change-timeseries-cmip6?tab=overview")
    st.link_button("Copernicus Emergency Management","https://emergency.copernicus.eu/")
    up=st.file_uploader("Authorized co-located tide and surge model CSV",type="csv")
    agree=st.checkbox("I verified compatible surge anomaly, tide datum, coordinates and UTC timestamps")
    if up and agree:
        df=models.tide_surge(up.getvalue());st.dataframe(df)
        name=st.selectbox("Location/reference",list(df.groupby(["lat","lon","vertical_reference"]).groups))
        f=df[(df.lat==name[0])&(df.lon==name[1])&(df.vertical_reference==name[2])]
        st.line_chart(f,x="time_utc",y=["tide_m","surge_m","still_water_estimate_m"])
        csv("imported_tide_surge.csv",df);dl("modeled_still_water.kmz",exports.samples(f,"External tide + surge point estimate","still_water_estimate_m","m","Imported compatible datum: "+str(name[2]),stamp="time_utc"))
def dashboard():
    head(412,"Source-aware coastal research dashboard; no combined risk ranking, warnings or evacuation recommendations. Use official authorities for real decisions.")
    for name in ("discharge","ensemble","rainfall","surge"):
        try:
            r,cat=p.snapshot(name);df=p.rows(r);st.write(name,cat,"retrieved",r["retrieved"],"valid",df.valid_utc.min(),"to",df.valid_utc.max(),"records",len(df))
        except Exception as e:st.warning(name+": "+str(e))
    extent=gis.EXTENTS["India"];fig,ax=g.map_base(extent,"Indian hydrography and Karnataka reference sites");ax.add_collection(LineCollection(gis.lines(geo("rivers"),extent),colors="#267bab",linewidths=.8));g.polygons(ax,gis.select_geo(geo("reservoirs"),extent));show(fig)
    st.subheader("Google Earth Pro downloads")
    for f in sorted((p.ROOT/"google_earth/coastal_v10c").glob("*.kmz")):dl(f.name,f.read_bytes())
    st.caption("Workflow: Refresh COASTAL V1.0C hydrology snapshots; see project README.")
    st.link_button("CWC India","https://cwc.gov.in/");st.link_button("IMD official warnings","https://mausam.imd.gov.in/");st.link_button("GloFAS official system","https://www.globalfloods.eu/")
def page(n):
    fn={401:flow,402:basin,403:rivers,404:dams,405:reservoirs,406:lambda:flow(406),407:numeric,408:runoff,409:flood_extent,410:lambda:basin(410),411:surge,412:dashboard}[n]
    try:fn()
    except Exception as e:st.error("Unable to render data: "+str(e))

"""Streamlit pages for the coastal research workbench. No WebGL required."""
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import io,json
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from . import engine as e,graphics as g,exports as k
from live_engine.coastal_v10a import coastline as c,kml as old_kml

DATA=e.DATA
NAMES={
388:"Global River Network Atlas",389:"Global River Basin Atlas",390:"Basin Rainfall Analysis",
391:"NASA GPM IMERG Rainfall",392:"Coastal Elevation and Bathymetry",393:"Ocean Sea Surface Temperature",
394:"Coastal Water Level and Storm Surge",395:"Historical Cyclone Landfall Statistics",
396:"Indian Coastal Districts",397:"Monsoon Rainfall Animation",398:"Flood Inundation and Satellite Observations",
399:"Global Coastal Weather Animation",400:"Advanced Coastal Data Status and Google Earth"}
def header(n,note):
    st.title(NAMES[n]);st.caption("COASTAL-V1.0B • Global Earth Digital Twin");st.info(note)
def region(default=0):return e.REGIONS[st.selectbox("Geographic region",list(e.REGIONS),index=default)]
def display(fig):st.pyplot(fig);plt.close(fig)
def dl(data,name):st.download_button("Download "+name,data,file_name=name,mime="application/vnd.google-earth.kmz" if name.endswith(".kmz") else "text/csv")
def use(key,loader,label="Fetch / refresh provider data"):
    if st.button(label,key="fetch_"+key):
        try:
            with st.spinner("Retrieving provider data…"):st.session_state[key]=loader()
        except Exception as exc:
            st.error("Provider unavailable or data invalid: "+str(exc))
            if key in st.session_state:st.warning("Previously retrieved result remains displayed; check its valid time.")
    return st.session_state.get(key)
@st.cache_data(ttl=900,show_spinner=False)
def cached_wms(kind,day,extent):return e.wms(kind,day,extent)
@st.cache_data(ttl=86400,show_spinner=False)
def cached_basins(name):return e.fetch_basins(name)
@st.cache_data(ttl=900,show_spinner=False)
def cached_weather(extent,var,hist):return e.weather_grid(extent,var,hist)
@st.cache_data(ttl=900,show_spinner=False)
def cached_water(lat,lon):return e.water_level(lat,lon)
@st.cache_data(ttl=86400,show_spinner=False)
def cached_sst(day):return e.get_sst(day)
@st.cache_data(show_spinner=False)
def districts():return e.geometries((DATA/"india_adm2_simplified.geojson").read_bytes())
@st.cache_data(show_spinner=False)
def coastal_districts():return e.near_coast_districts(districts())
@st.cache_data(show_spinner=False)
def archive():return e.track_data((DATA/"ibtracs_NI_2015_2024.csv").read_bytes())
@st.cache_data(show_spinner=False)
def history(years,extent):return e.crossing_history(archive()[0],years,extent)

def rivers():
    header(388,"Natural Earth 1:50m river and lake centerlines: generalized major waterways, not a complete river inventory.")
    ext=region();fig,ax=g.map_base(ext,"Major rivers and coastal context",True)
    st.metric("Global line parts",len(c.rivers()));display(fig)
    dl(old_kml.kmz(title="Global major rivers",scale=50,rivers=True),"major_rivers.kmz")
    st.link_button("HydroRIVERS higher-resolution source","https://www.hydrosheds.org/products/hydrorivers")
def basins():
    header(389,"HydroBASINS v1c, Pfafstetter level 3. All nine geographic source regions are supported. Download on demand; read provider license before use.")
    name=st.selectbox("HydroBASINS region",list(e.BASIN_REGIONS),index=2)
    st.link_button("HydroBASINS documentation and terms","https://www.hydrosheds.org/products/hydrobasins")
    agree=st.checkbox("I have reviewed the HydroBASINS terms for this use")
    up=st.file_uploader("Or upload authorized polygon GeoJSON",type=["geojson","json"])
    r=None
    if up:r=(e.geometries(up.getvalue()),"User-provided GeoJSON")
    elif agree:r=use("basins_"+name,lambda:cached_basins(name))
    if r:
        f,source=r; st.caption(source);st.metric("Basin features",len(f))
        ext=(min(p.bounds[0] for _,p in f),min(p.bounds[1] for _,p in f),max(p.bounds[2] for _,p in f),max(p.bounds[3] for _,p in f))
        fig,ax=g.map_base(ext,"Basin boundaries");g.polygons(ax,f);display(fig)
        st.dataframe(pd.DataFrame([p for p,_ in f]),hide_index=True)
        dl(k.polygon_kmz(f,"HydroBASINS / uploaded basins",source+" • Lehner & Grill (2013), hydrosheds.org"),"river_basins.kmz")
def basin_rain():
    header(390,"Cell-center estimate of area-weighted rainfall over supplied regular grid cells; not complete basin coverage unless the grid covers the whole basin. No flow-routing calculation.")
    p=st.file_uploader("Basin polygon GeoJSON",type=["geojson","json"])
    r=st.file_uploader("Gridded rainfall CSV: lat, lon, rain_mm",type="csv")
    label=st.text_input("Provider / product / accumulation period (UTC)")
    dl((DATA/"rain_grid_template.csv").read_bytes(),"rain_grid_template.csv")
    if p and r and label.strip():
        f=e.geometries(p.getvalue());df=e.numeric_csv(r.getvalue(),"rain_mm")
        if (df.rain_mm.dropna()<0).any():raise ValueError("Rainfall cannot be negative")
        index=st.selectbox("Polygon index",list(range(len(f))));props,geom=f[index]
        result=e.basin_mean(df,"rain_mm",geom)
        st.write(result);st.caption(label+" • availability is relative to supplied centers inside selected polygon.")
        fig,ax=g.map_base(geom.bounds,"Cell centers within regional extent");g.polygons(ax,[(props,geom)]);pts=df.dropna();m=ax.scatter(pts.lon,pts.lat,c=pts.rain_mm,cmap="Blues");fig.colorbar(m,ax=ax,label="mm");display(fig)
def imagery(kind):
    n={"rain":391,"flood":398,"sst":393}[kind];title=NAMES[n]
    header(n,{"rain":"NASA IMERG precipitation-rate imagery. Rendered imagery only: colors are not numerical precipitation retrievals.",
              "flood":"NASA VIIRS 3-day combined flood observation imagery. Cloud, sensor gaps and classifications limit interpretation; no predicted flood extent.",
              "sst":"NASA GHRSST MUR25 analysis imagery; numerical NOAA OISST archive and user CSV options are separate."}[kind])
    mode=st.radio("Source",["Bundled historical image","Fetch selected date from NASA GIBS","Latest scheduled snapshot"]+(["NOAA OISST numerical archive","Import numerical CSV"] if kind=="sst" else []),horizontal=True)
    if mode in ("Bundled historical image","Fetch selected date from NASA GIBS","Latest scheduled snapshot"):
        if mode.startswith("Bundled"):
            day=date(2025,8,15);ext=e.REGIONS["India & northern Indian Ocean"];name={"rain":"imerg","flood":"flood","sst":"sst"}[kind]
            result=((DATA/f"{name}_{day}.png").read_bytes(),"Bundled NASA GIBS archive")
        elif mode=="Latest scheduled snapshot":
            import hashlib
            snapshot=DATA/"latest";manifest=snapshot/"manifest.json"
            if not manifest.exists():st.info("Run the coastal refresh workflow first.");return
            record=json.loads(manifest.read_text()).get(kind)
            if not record:st.info("No successful refresh for this layer.");return
            day=record["date"];ext=e.bbox(record["extent"]);img=(snapshot/f"{kind}.png").read_bytes()
            if hashlib.sha256(img).hexdigest()!=record["sha256"]:raise ValueError("Snapshot checksum mismatch")
            st.caption("Scheduled provider snapshot; check displayed valid date for freshness.")
            result=(img,record["source"])
        else:
            ext=region();day=st.date_input("UTC date",value=datetime.now(timezone.utc).date()-timedelta(days=2),max_value=datetime.now(timezone.utc).date())
            result=use(f"wms_{kind}_{day}_{ext}",lambda:cached_wms(kind,day,ext))
        if result:
            img,src=result
            fig,ax=g.map_base(ext,title+" • "+str(day));from PIL import Image
            ax.imshow(Image.open(io.BytesIO(img)),extent=(ext[0],ext[2],ext[1],ext[3]),origin="upper",zorder=0);display(fig)
            st.caption(f"{src} • {e.LAYERS[kind]} • UTC date {day} • WMS color-rendered imagery; transparency means no rendered pixel, not necessarily zero.")
            st.image(str(DATA/f"{kind}_legend.png"),caption="NASA GIBS provider legend")
            st.link_button("NASA Worldview (product legends)","https://worldview.earthdata.nasa.gov/")
            dl(k.overlay(img,ext,title,src+" • "+e.LAYERS[kind],str(day),(DATA/f"{kind}_legend.png").read_bytes()),kind+"_imagery.kmz")
    elif kind=="sst":
        if mode.startswith("NOAA"):
            day=st.date_input("Archived UTC date",date(2025,8,15),max_value=datetime.now(timezone.utc).date()-timedelta(days=30))
            result=use("oisst_"+str(day),lambda:cached_sst(day))
        else:
            up=st.file_uploader("CSV: lat, lon, sst (°C)",type="csv");source=st.text_input("Source and UTC date")
            result=(e.numeric_csv(up.getvalue(),"sst"),source) if up and source.strip() else None
        if result:
            df,src=result;st.caption(str(src));display(g.scalar((-180,-90,180,90),df,"sst","Available SST cells","°C","turbo"))
            dl(df.to_csv(index=False).encode(),"sst_grid.csv")
            d=df.dropna();dl(old_kml.kmz([dict(lat=r.lat,lon=r.lon,label=f"{r.sst:.2f} °C",detail=str(src)) for r in d.itertuples()],include_coast=False,title="SST sampled cells"),"sst_cells.kmz")
    if kind=="flood":
        st.subheader("Import observed or modeled inundation polygons")
        up=st.file_uploader("Authorized GeoJSON polygons",type=["json","geojson"]);src=st.text_input("Source, UTC observation/model date and product")
        if up and src.strip():
            f=e.geometries(up.getvalue());ext=(min(p.bounds[0] for _,p in f),min(p.bounds[1] for _,p in f),max(p.bounds[2] for _,p in f),max(p.bounds[3] for _,p in f));fig,ax=g.map_base(ext,"Imported extent (unverified)");g.polygons(ax,f,"#3269c1");display(fig);dl(k.polygon_kmz(f,"Imported flood extent",src),"imported_flood.kmz")
def terrain():
    header(392,"NOAA ETOPO 2022 elevation relative to provider vertical datum. Bundled Karnataka region only, 0.05° sampling. Not navigation or flood-depth data.")
    path=e.ROOT/"data/seismic_v10l/fixtures/etopo_2022_region.csv"
    df=e.numeric_csv(path.read_bytes(),"elevation_m",True);st.caption("NOAA ETOPO 2022 · CC0; archived regional subset • positive up, metres")
    ext=(df.lon.min(),df.lat.min(),df.lon.max(),df.lat.max());st.metric("Archived grid cells",len(df))
    display(g.scalar(ext,df,"elevation_m","Regional elevation and bathymetry","m","terrain"));dl(path.read_bytes(),"etopo_2022_region.csv")
    dl((e.ROOT/"google_earth/seismic_v10l/terrain_overlay.kmz").read_bytes(),"terrain_overlay.kmz")
def water():
    header(394,"Marine model sea-level height relative to mean sea level is a combined water-level quantity, NOT a surge-only forecast. Compare only compatible vertical references; not an evacuation tool.")
    site=st.selectbox("Offshore model sample",list(c.MARINE_SITES));lat,lon=c.MARINE_SITES[site]
    r=use("water_"+site,lambda:cached_water(lat,lon))
    if r:
        st.caption(r["source"]+" • provider grid "+str(r["grid"])+" • retrieved "+r["retrieved"])
        var="sea_level_height_msl";df=pd.DataFrame({"time":pd.to_datetime(r["times"]),var:r["series"][var]});st.line_chart(df,x="time",y=var);dl(df.to_csv(index=False).encode(),"combined_water_level.csv")
        dl(old_kml.kmz(old_kml.series_points(r,var),title="Combined water-level model sample"),"combined_water_level.kmz")
    st.subheader("Import a surge-only model dataset")
    dl((DATA/"surge_import_template.csv").read_bytes(),"surge_import_template.csv")
    up=st.file_uploader("Surge model CSV",type="csv")
    if up:
        df=e.surge_import(up.getvalue());st.dataframe(df,hide_index=True)
        pts=[dict(lat=r.lat,lon=r.lon,label=f"{r.surge_m:.2f} m surge",detail=f"Imported | {r.source} | {r.vertical_reference}",time=r.time_utc.isoformat()) for r in df.itertuples()]
        dl(old_kml.kmz(pts,title="Imported surge-only model records"),"surge_model.kmz")
def cyclones():
    header(395,"NOAA IBTrACS v4r01 North Indian Ocean seasons 2015–2024. The analysis identifies approximate sea→land transitions using Natural Earth 1:50m land polygons, not official landfall coordinates, cyclone intensity at landfall or warnings.")
    tracks,rejected=archive();st.metric("Archive tracks (non-spur)",len(tracks));st.caption(f"{rejected} rejected or conflicting fixes; NOAA IBTrACS multi-agency best tracks.")
    years=st.slider("Storm start year range",2015,2024,(2020,2024));ext=region()
    result=use(f"cross_{years}_{ext}",lambda:history(years,ext),"Analyze estimated coastline crossings")
    if result:
        rows,count,skipped=result;st.write(f"Tracks examined: {count} • skipped track intervals: {skipped} • estimated transitions: {len(rows)}")
        fig,ax=g.map_base(ext,"Historical tracks and estimated sea-to-land transitions")
        for fs in tracks.values():
            if years[0]<=fs[0].time.year<=years[1]:ax.plot([p.lon for p in fs],[p.lat for p in fs],alpha=.3,lw=.7,color="#436790")
        if rows:
            df=pd.DataFrame(rows);ax.scatter(df.lon,df.lat,c="#cf522e",s=20);st.bar_chart(df.groupby("year").size().rename("estimated crossings"));st.dataframe(df,hide_index=True)
            dl(df.to_csv(index=False).encode(),"estimated_crossings.csv")
            dl(old_kml.kmz([dict(lat=r["lat"],lon=r["lon"],label=r["name"]+" estimated crossing",time=r["time"],detail="Historical geometry-derived transition, not official landfall") for r in rows],title="IBTrACS estimated crossings",scale=50),"estimated_crossings.kmz")
        display(fig)
def india():
    header(396,"geoBoundaries India ADM2 (2021 representation); generalized boundaries and approximate coastal screening within 0.10° of Natural Earth coastline. Not an official coastal-district register; historical and disputed boundaries may differ.")
    ext=region();screen=st.checkbox("Only coastal proximity candidates",value=True);f=coastal_districts() if screen else districts()
    from shapely.geometry import box
    f=[(p,z) for p,z in f if z.intersects(box(*ext))];st.metric("District geometries in view",len(f));fig,ax=g.map_base(ext,"Coastal district screening");g.polygons(ax,f);display(fig)
    st.dataframe([p for p,z in f],hide_index=True)
    if f:dl(k.polygon_kmz(f,"India ADM2 context","geoBoundaries / Pathways Data Pvt. Ltd. / lgdirectory.gov.in • ODbL 1.0; generalized 2021 geography"),"india_districts.kmz")
def animation(historical=False):
    n=397 if historical else 399
    header(n,"20 independent requested model sample points per region. Actual provider coordinates may differ; no interpolation, full-resolution weather grid, or continuous wind field. Animation shows actual valid timestamps.")
    ext=region();var="precipitation_sum" if historical else st.selectbox("Model variable",["precipitation","temperature_2m","wind_speed_10m","pressure_msl","cloud_cover"])
    hist=None
    if historical:
        a=st.date_input("UTC start date",date(2025,7,1));b=st.date_input("UTC end date",date(2025,7,15));hist=(str(a),str(b))
    result=use(f"anim_{ext}_{var}_{hist}",lambda:cached_weather(ext,var,hist))
    if result:
        df,unit,source,retrieved=result;st.caption(f"{source} • {var} • {unit} • retrieved {retrieved}")
        d=df.dropna(subset=["value"]).copy()
        if d.empty:st.warning("No valid provider values.");return
        import plotly.express as px
        import plotly.graph_objects as go
        fig=px.scatter(d,x="requested_lon",y="requested_lat",color="value",animation_frame="time",
          hover_data=["lat","lon"],range_x=[ext[0],ext[2]],range_y=[ext[1],ext[3]],
          range_color=[float(d.value.min()),float(d.value.max())+1e-9],color_continuous_scale="Viridis",
          labels={"requested_lon":"Requested longitude (°)","requested_lat":"Requested latitude (°)","value":unit})
        xx=[];yy=[]
        for line in c.lines(110):
            for part in old_kml.split(line):
                xx.extend([p[0] for p in part]+[None]);yy.extend([p[1] for p in part]+[None])
        fig.add_trace(go.Scatter(x=xx,y=yy,mode="lines",line=dict(width=.7,color="#7a8792"),hoverinfo="skip",showlegend=False))
        fig.update_traces(marker_size=14,selector=dict(mode="markers"));fig.update_layout(height=560)
        st.plotly_chart(fig);dl(df.to_csv(index=False).encode(),"weather_timeline.csv")
        pts=[dict(lat=r.lat,lon=r.lon,label=f"{r.value:.2f} {unit}",detail=f"{source}; requested {r.requested_lat},{r.requested_lon}; retrieved {retrieved}",time=r.time) for r in d.itertuples()]
        dl(old_kml.kmz(pts,title="Timed model sample locations"),"weather_timeline.kmz")
def status():
    header(400,"Source provenance, installed data inventory, Google Earth Pro exports and official provider links. No continuous background acquisition is implied.")
    st.json(json.loads((DATA/"provenance.json").read_text()))
    f=sorted((e.ROOT/"google_earth/coastal_v10b").glob("*.kmz"))
    for p in f:dl(p.read_bytes(),p.name)
    st.subheader("Run live updates");st.code("python scripts/coastal_v10b_gateway.py --port 8769",language="bash")
    st.caption("Open localhost NetworkLink in Google Earth Pro. Streamlit pages fetch on demand; 15-minute cache for forecast and WMS, 24 hours for archive data.")
    for label,url in [("NASA GIBS","https://www.earthdata.nasa.gov/data/tools/gibs"),("NOAA IBTrACS","https://www.ncei.noaa.gov/products/international-best-track-archive"),("HydroBASINS","https://www.hydrosheds.org/products/hydrobasins"),("IMD cyclone advisories","https://rsmcnewdelhi.imd.gov.in/")]:st.link_button(label,url)
def page(n):
    fn={388:rivers,389:basins,390:basin_rain,391:lambda:imagery("rain"),392:terrain,393:lambda:imagery("sst"),394:water,395:cyclones,396:india,397:lambda:animation(True),398:lambda:imagery("flood"),399:animation,400:status}[n]
    try:fn()
    except Exception as exc:st.error("Unable to render layer: "+str(exc))

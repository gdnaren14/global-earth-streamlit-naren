"""Twelve Streamlit research pages. CPU-rendered maps; explicit source categories."""
import json,io,hashlib
from datetime import date,timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.collections import LineCollection
from . import terrain as t,hydraulics as h,satellite as s,providers as p,exports as e,archive as ar
D=p.DATA
NAMES={413:"DEM Watershed Delineation",414:"River Flow Direction and Accumulation",415:"Catchment Drainage Network",416:"Reservoir Storage Elevation Curves",417:"Reservoir Water Balance",418:"River Hydraulic Reference Simulation",419:"Sentinel-1 SAR Flood Mapping",420:"Satellite Reservoir Surface Area",421:"NASA SWOT Rivers and Lakes",422:"Western Ghats Extreme Rainfall",423:"Historical Flood Extent Database",424:"Integrated Hydrological Digital Twin"}
NOTE="Research visualization only. Not a calibrated inundation forecast, official warning, reservoir operating instruction or evacuation tool."
SAR_COLS=["latitude","longitude","before_db","after_db","valid_mask"]
WATER_COLS=["latitude","longitude","before_water","after_water"]
SWOT_COLS=["feature_id","granule_id","time_utc","latitude","longitude","wse_m","quality_flag","vertical_reference","source"]
HIST_COLS=["event","date_utc","region","method","source","mapped_water_km2","valid_coverage_km2"]
def download(name,data):
    st.download_button("Download "+name,data,file_name=name)
def dfdownload(name,d):download(name,d.to_csv(index=False).encode())
def template(name):download(name,(D/"templates"/name).read_bytes())
def show(fig):st.pyplot(fig);plt.close(fig)
def plot(g,z,title,cmap="viridis",label="",classes=None):
    fig,ax=plt.subplots(figsize=(9,6));x=ax.imshow(z,extent=g.bounds,origin="lower",cmap=cmap,interpolation="nearest",aspect=1/np.cos(np.radians(np.mean(g.lat))))
    if classes:
        x.set_clim(-.5,len(classes)-.5);bar=fig.colorbar(x,ax=ax,shrink=.82,ticks=range(len(classes)));bar.ax.set_yticklabels(classes)
    else:fig.colorbar(x,ax=ax,shrink=.82,label=label)
    ax.set(xlabel="Longitude (°E)",ylabel="Latitude (°N)",title=title);fig.tight_layout();return fig,ax
def upl(name,required,optional=()):
    u=st.file_uploader(name,type=["csv"])
    return t.read_csv(u.getvalue(),required,optional=optional) if u else None
@st.cache_data(show_spinner=False)
def dem_result(raw,old):
    g=t.dem(raw,old);return g,t.drainage(g)
def get_dem():
    up=st.file_uploader("Optional regular WGS84 DEM CSV",type=["csv"])
    if up:
        st.caption("User terrain • elevations in metres; positive land only. Validate vertical datum and coverage.")
        return (*dem_result(up.getvalue(),False),"User-supplied regular DEM")
    raw=(D/"archive/etopo_2022_region.csv").read_bytes();meta=json.loads((D/"archive/terrain_provenance.json").read_text())
    if hashlib.sha256(raw).hexdigest()!=meta["sha256"]:raise ValueError("ETOPO checksum mismatch")
    st.caption(f'{meta["provider"]} • archived {meta["retrieved_utc_recorded"]} • sampling 0.05° (~5.5 km) • EGM2008')
    return (*dem_result(raw,True),"NOAA ETOPO 2022 regional archive, 0.05° sampling")
def terrain_tool(n):
    st.warning("Strictly downhill D8; excludes elevations ≤0 and missing cells, leaves flats/pits unresolved, no hydrologic conditioning. Coarse terrain does not resolve real channels or property-scale flooding.")
    template("dem_template.csv");g,r,source=get_dem();to,a,c,terminal,slope,_=r
    st.write(f"{g.z.shape[0]} × {g.z.shape[1]} terrain cells; {int((to!=-2).sum())} positive land cells; {int((terminal=='interior pit').sum())} unresolved interior pits")
    note=source+"; unconditioned D8; research only"
    if n==413:
        iy=int(st.number_input("Outlet latitude row (south to north)",min_value=0,max_value=len(g.lat)-1,value=int(np.where(to!=-2)[0][len(np.where(to!=-2)[0])//2])))
        avail=np.where(to[iy]!=-2)[0]
        if not len(avail):st.info("No positive land at selected row.");return
        ix=st.selectbox("Outlet longitude column",list(map(int,avail)),index=len(avail)//2)
        m=t.watershed(g,r,iy,ix);st.metric("Modeled upstream area (km²)",f"{g.area[m].sum():,.1f}");st.caption(f"Outlet centre {g.lat[iy]:.5f}° N, {g.lon[ix]:.5f}° E")
        fig,ax=plot(g,g.z,"Terrain and computed upstream cells","terrain","m");ax.imshow(np.where(m,1.,np.nan),extent=g.bounds,origin="lower",cmap="winter",vmin=0,vmax=1,alpha=.68,interpolation="nearest");ax.scatter(g.lon[ix],g.lat[iy],marker="x",color="red");show(fig)
        df=t.cells(g,r);df["upstream_of_selected"]=m.ravel();dfdownload("watershed_cells.csv",df);download("watershed.kmz",e.grid_kmz(g,np.where(m,1.,np.nan),"Computed upstream area",note,"winter",0,1))
    elif n==414:
        mode=st.radio("Display",["Contributing area (log10 km²)","Downslope gradient","Terminal type"])
        if mode.startswith("Contributing"):z=np.log10(np.where(to!=-2,a,np.nan));cm="viridis";label="log10 km²";cl=None
        elif mode.startswith("Downslope"):z=slope;cm="magma";label="m/m";cl=None
        else:z=np.full(g.z.shape,np.nan);cl=["drains","edge terminal","coastal terminal","interior pit"]
        if mode=="Terminal type":
            for i,x in enumerate(cl):z[terminal==x]=i
            cm=ListedColormap(["#386e65","#f0ad4e","#3578b8","#b64141"]);label=""
        fig,ax=plot(g,z,mode,cm,label,cl)
        if mode.startswith("Contributing"):
            ij=np.argwhere(to>=0)[::max(1,int((to>=0).sum())//450)];ids=to[ij[:,0],ij[:,1]];u,v=np.divmod(ids,len(g.lon))
            ax.quiver(g.lon[ij[:,1]],g.lat[ij[:,0]],g.lon[v]-g.lon[ij[:,1]],g.lat[u]-g.lat[ij[:,0]],angles="xy",scale_units="xy",scale=1,color="#fafafa",width=.002)
        show(fig);dfdownload("flow_cells.csv",t.cells(g,r));download("flow_accumulation.kmz",e.grid_kmz(g,np.log10(np.where(to!=-2,a,np.nan)),"Log10 contributing km²",note))
    else:
        limit=st.number_input("Minimum contributing area km²",min_value=.001,value=200.,step=25.);df=t.network(g,r,limit)
        st.metric("Extracted directed cell links",len(df));fig,ax=plot(g,g.z,"Approximate drainage network","terrain","m")
        if len(df):
            lines=df[["longitude","latitude","to_longitude","to_latitude"]].to_numpy().reshape(-1,2,2);ax.add_collection(LineCollection(lines,colors="#005baa",linewidths=1.2))
        show(fig);dfdownload("drainage_network.csv",df)
        if len(df):download("drainage_network.kmz",e.network_kmz(df,"Computed drainage network",note))
def curve():
    st.info("Storage curve is user-surveyed data or a clearly labeled illustrative example; no actual reservoir capacity assumed. Vertical datum must be consistent.")
    template("storage_curve_example.csv");d=upl("Surveyed storage curve CSV",["elevation_m","storage_m3"]);sample=d is None
    if sample:d=pd.read_csv(D/"templates/storage_curve_example.csv")
    st.caption("SYNTHETIC example" if sample else "User-supplied curve; verify survey and datum")
    datum=st.text_input("Vertical reference / datum",value="Illustrative local reference" if sample else "")
    if not datum.strip():st.warning("Enter consistent datum.");return
    h.storage_curve(d,d.elevation_m)
    val=st.slider("Elevation (m)",float(d.elevation_m.min()),float(d.elevation_m.max()),float(d.elevation_m.median()))
    st.metric("Interpolated storage (m³)",f"{h.storage_curve(d,[val])[0]:,.0f}");st.line_chart(d,x="elevation_m",y="storage_m3");dfdownload("curve.csv",d)
def balance():
    st.info("Interval accounting, not gate-operation or dam-release advice. No reservoir capacity or spillway physics. Signed net surface volume = precipitation minus evaporation and other explicitly included surface terms.")
    template("water_balance_example.csv");d=upl("Interval mean flow CSV",["interval_start_utc","duration_h","inflow_m3s","outflow_m3s"],["net_surface_m3","observed_end_storage_m3"]);sample=d is None
    if sample:d=pd.read_csv(D/"templates/water_balance_example.csv")
    st.caption("SYNTHETIC example" if sample else "User-supplied flow and storage records")
    initial=st.number_input("Initial storage (m³)",min_value=0.,value=1e6 if sample else 0.,step=10000.)
    out=h.balance(d,initial);st.line_chart(out,x="interval_end_utc",y="calculated_storage_m3");st.dataframe(out,hide_index=True);dfdownload("water_balance.csv",out)
def hydraulic():
    st.info("Generic trapezoidal uniform reach with assumed slope and Manning roughness. No site calibration, dam-break, backwater, floodplain or unsteady hydraulics.")
    w=st.number_input("Channel bottom width (m)",1.,100.,8.);side=st.number_input("Side slope (horizontal/vertical)",0.,5.,1.);n=st.slider("Assumed Manning n",.015,.15,.04,step=.005);sl=st.number_input("Assumed friction slope (m/m)",.00001,.05,.001,format="%.5f",step=.0001)
    depths=np.linspace(.1,5,50);d=h.manning(depths,w,side,n,sl);st.line_chart(d,x="depth_m",y="discharge_m3_s");st.dataframe(d,hide_index=True);dfdownload("generic_uniform_flow_curve.csv",d)
@st.cache_data(ttl=3600,show_spinner=False)
def get_cat(kind,bbox,start,end):return p.catalogue(kind,bbox,start=start,end=end)
def catalog(kind,name):
    st.subheader(kind+" catalogue (metadata only)")
    st.caption("Granule match means catalogue footprint intersects the region, not a confirmed measurement or flood at any location.")
    mode=st.radio("Catalogue mode",["Saved metadata","Query NASA CMR"],key=name)
    obj=None
    if mode=="Saved metadata":
        try:obj,where=p.read_snapshot(name);st.caption("Saved "+where)
        except ValueError as exc:st.info(str(exc))
    else:
        a=st.date_input("From UTC",date.today()-timedelta(days=30),key=name+"a");b=st.date_input("Through UTC",date.today(),key=name+"b")
        west=st.number_input("West longitude",-180.,180.,73.5,key=name+"w");south=st.number_input("South latitude",-90.,90.,11.5,key=name+"s");east=st.number_input("East longitude",-180.,180.,78.5,key=name+"e");north=st.number_input("North latitude",-90.,90.,15.5,key=name+"n")
        if st.button("Query NASA catalogue",key=name+"go"):
            try:st.session_state[name+"result"]=get_cat(kind,(west,south,east,north),a,b)
            except Exception as exc:st.warning("NASA catalogue request failed: "+str(exc))
        obj=st.session_state.get(name+"result")
    if obj:
        st.caption(f"Retrieved {obj['retrieved_utc']} · {obj['region_bbox']} · {obj['collection']}")
        st.dataframe(pd.DataFrame(obj["entries"]),hide_index=True);download(name+".json",json.dumps(obj,indent=2).encode())
    st.link_button("Open NASA data product","https://podaac.jpl.nasa.gov/dataset/"+p.COLLECTIONS[kind])
def water(n):
    sar=n==419
    if sar:
        st.warning("Candidate open-water change from user-processed, coregistered terrain-corrected same-pol SAR backscatter dB. Shadow, vegetation, wind and incidence angle may confound change. Not a validated flood classifier.")
        catalog("Sentinel-1 water extent","sar_catalogue")
        mode=st.radio("Analysis input",["Normalized provider water masks","Calibrated SAR dB pair"])
    else:
        catalog("Optical water extent","optical_catalogue");st.info("Import two normalized water masks clipped to the same reservoir analysis extent. Surface-water area, not storage volume; unknown/cloud pixels excluded from both dates.");mode="Normalized provider water masks"
    db=mode=="Calibrated SAR dB pair";name="sar_pair_template.csv" if db else "water_pair_template.csv";template(name)
    d=upl("Authorized paired pixel CSV",SAR_COLS if db else WATER_COLS)
    if d is None:st.caption("Numerical analysis awaits your authorized data. Template is synthetic schema example, not a satellite observation.");return
    source=st.text_input("Product, granule IDs, processing method and quality masking")
    before=st.date_input("Before date",date.today()-timedelta(days=12));after=st.date_input("After date",date.today())
    if before>=after or not source.strip():st.warning("Provide provenance and ordered acquisition dates.");return
    threshold=st.slider("Water backscatter threshold (dB)",-35,-5,-17) if db else -17;drop=st.slider("Minimum backscatter decrease (dB)",0,15,3) if db else 3
    g,z,a=s.class_change(d,db,threshold,drop)
    st.dataframe(pd.DataFrame([a]),hide_index=True);cl=["Other valid","Persistent water","Lost water","Candidate new water"]+(["Uncertain transition"] if db else []);cm=ListedColormap(["#d2cbb9","#237fba","#ed9947","#11b4ad"]+(["#7960a1"] if db else []))
    fig,_=plot(g,z,"Paired water classification (unknown transparent)",cm,classes=cl);show(fig)
    note=f"User input: {source}; {before} to {after}; paired valid cells only; not verified actual flood"
    download("water_change.kmz",e.grid_kmz(g,z,"Paired water classes: 0 other, 1 persistent, 2 lost, 3 candidate new"+(", 4 uncertain" if db else ""),note,cm,0,len(cl)-1))
    dfdownload("water_change.csv",pd.DataFrame(dict(latitude=np.repeat(g.lat,len(g.lon)),longitude=np.tile(g.lon,len(g.lat)),change_class=z.ravel())))
def swot():
    st.info("Search NASA SWOT Version D metadata, then import authorized normalized reach/lake measurements. No direct satellite telemetry. Select product-specific quality flags after reviewing the product documentation.")
    mode=st.radio("Collection",["SWOT rivers","SWOT lakes"]);catalog(mode,"swot_rivers" if mode.endswith("rivers") else "swot_lakes")
    template("swot_observations_template.csv");d=upl("Normalized observation CSV",SWOT_COLS,["area_km2","discharge_m3s"])
    if d is None:return
    raw=st.text_input("Accepted quality flag integers (comma separated)",value="")
    if not raw.strip():st.warning("Enter interpreted accepted flags from this product's documentation.");return
    flags=[int(x) for x in raw.split(",")];d=s.swot(d,flags);st.dataframe(d,hide_index=True);accepted=d[d.accepted]
    if not len(accepted):st.warning("No accepted finite water elevations.");return
    f=st.selectbox("Feature ID",list(accepted.feature_id.unique()));a=accepted[accepted.feature_id==f]
    if a.vertical_reference.nunique()!=1:st.warning("Mixed vertical reference; cannot chart together.")
    else:st.line_chart(a,x="time_utc",y="wse_m")
    st.caption("User-provided normalized measurements; filtering does not independently validate data.")
    dfdownload("swot_filtered.csv",d);rows=a.copy();rows["time_utc"]=rows.time_utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ");download("swot_points.kmz",e.points_kmz(rows.to_dict("records"),"User-provided SWOT filtered points","User-normalized SWOT; check product, datum and flags","wse_m","feature_id","time_utc"))
@st.cache_data(ttl=86400,show_spinner=False)
def rain_fetch(site,start,end):return p.rain([site],start,end)
def rainfall():
    st.info("ERA5 point precipitation analysis. Empirical sample percentiles and consecutive-day rolling totals, not extreme-event return periods, basin rainfall or live gauge observations.")
    mode=st.radio("Rain data",["Saved ERA5 archive","Fetch historical ERA5","Upload daily CSV"]);template("rainfall_template.csv")
    if mode=="Upload daily CSV":
        d=upl("Date and precipitation CSV",["date_utc","precipitation_mm"]);obj=None
        if d is None:return
        st.caption("User-supplied precipitation")
    elif mode=="Saved ERA5 archive":
        obj,_=p.rainfall_archive()
    else:
        site=st.selectbox("Requested location",list(p.SITES));a=st.date_input("Start UTC",date(2025,1,1));b=st.date_input("End UTC",date(2025,12,31))
        if st.button("Fetch ERA5 archive"):
            try:st.session_state["rain_obj"]=rain_fetch(site,a,b)
            except Exception as exc:st.warning("Request failed: "+str(exc))
        obj=st.session_state.get("rain_obj")
        if obj is None:return
    if obj:
        st.caption(f"{obj['kind']} · retrieved {obj['retrieved_utc']}");which=st.selectbox("Returned point",[x["site"] for x in obj["series"]]);x=next(x for x in obj["series"] if x["site"]==which);st.write("Requested:",x["requested"],"Returned model grid:",x["grid"]);d=pd.DataFrame({"date_utc":x["date_utc"],"precipitation_mm":x["precipitation_mm"]})
    window=st.slider("Rolling consecutive days",1,30,3);out,stats=h.rainfall_summary(d,window);st.dataframe(pd.DataFrame([stats]),hide_index=True);st.line_chart(out,x="date_utc",y=["precipitation_mm","rolling_mm"]);dfdownload("rainfall_analysis.csv",out)
    if obj:
        download("era5_point_rainfall.kmz",e.points_kmz([{"latitude":x["grid"][0],"longitude":x["grid"][1],"site":x["site"],"daily_p95_mm":round(stats["daily_p95_mm"],2)}],"ERA5 daily sample p95 (mm)",obj["source"]+"; model grid point empirical statistic, not observed or basin mean","daily_p95_mm"))

@st.cache_data(ttl=3600,show_spinner=False)
def get_image(day,box):return p.flood_image(day,box)
def historical():
    meta=json.loads((D/"archive/provenance.json").read_text())["imagery"];st.caption(f"{meta['provider']} · VIIRS Combined Flood 3-Day · {meta['date']} · region 65–100°E, 5–30°N")
    st.image(str(D/"archive/flood_2025-08-15.png"),caption="Actual archived rendered imagery; not a numeric water mask");st.image(str(D/"archive/flood_legend.png"),caption="Source layer legend")
    download("viirs_flood_archive.kmz",e.image_kmz((D/"archive/flood_2025-08-15.png").read_bytes(),(65,100,5,30),"VIIRS Combined Flood 3-Day 2025-08-15",meta["provider"]+"; rendered imagery; no numeric area inferred"))
    with st.expander("Fetch dated VIIRS flood imagery from NASA GIBS"):
        day=st.date_input("Imagery date",date.today()-timedelta(days=3))
        region=st.selectbox("Image region",["Karnataka coast","India & northern Indian Ocean","Bay of Bengal"])
        box={"Karnataka coast":(73,11,79,16),"India & northern Indian Ocean":(65,5,100,30),"Bay of Bengal":(78,5,100,26)}[region]
        if st.button("Fetch NASA flood image"):
            try:
                st.session_state["gibs_result"]=get_image(day,box)
            except Exception as exc:st.warning("Source request unavailable: "+str(exc))
        if "gibs_result" in st.session_state:
            raw,r=st.session_state["gibs_result"];w,s,east,n=r["bbox"]
            st.caption(f"Requested image date {r['date']} · retrieved {r['retrieved_utc']} · extent {r['bbox']}. Blank/transparent image pixels do not prove absence of flooding.")
            st.image(raw)
            download("viirs_flood_selected.kmz",e.image_kmz(raw,(w,east,s,n),"VIIRS 3-day flood imagery "+r["date"],r["source"]+"; rendered imagery only"))
    st.subheader("Import historical mapped water event catalogue");template("flood_history_template.csv");d=upl("Historical flood inventory CSV",HIST_COLS)
    base=pd.read_csv(D/"archive/flood_archive_catalogue.csv")
    combined=base if d is None else pd.concat([base,d],ignore_index=True)
    a=st.date_input("Archive search start",date(2000,1,1));b=st.date_input("Archive search end",date.today())
    search=st.text_input("Filter archive by region, event, method or source")
    result=ar.query(combined,a,b,search)
    st.dataframe(result,hide_index=True);dfdownload("flood_history_filtered.csv",result)
    download("flood_archive.sqlite",ar.db_bytes(combined))
    st.caption("SQLite database generated for download; uploads are not permanently stored in this cloud app. No numeric area inferred from VIIRS colors. Do not compare areas across varying sensors, masks or coverage without harmonization.")
def integrated():
    st.write("Terrain topology, reservoir reference arithmetic, public satellite catalogue, authorized observations, historical rainfall and flood imagery.")
    st.metric("Research modules",12);st.subheader("Data status")
    rows=[]
    for k in ("sar_catalogue","optical_catalogue","swot_rivers","swot_lakes","annual_rainfall"):
        try:o,where=p.read_snapshot(k);rows.append({"dataset":k,"status":where,"records":len(o.get("entries",o.get("series",[]))),"retrieved UTC":o["retrieved_utc"]})
        except (ValueError,OSError) as ex:rows.append({"dataset":k,"status":str(ex)})
    st.dataframe(rows,hide_index=True)
    for status in (D/"archive/refresh_status.json",D/"latest/refresh_status.json"):
        if status.exists():
            with st.expander(str(status.parent.name)+" refresh status"):st.json(json.loads(status.read_text()))
    st.caption("For actual surface-water measurements import authorized data in pages 419–421. No synthetic measurements substituted for missing source feeds.")
    st.subheader("Open modules")
    for n,name in NAMES.items():
        if n==424:continue
        st.write(f"{n} — {name}")
    for n in (412,406,407,409,410,411):
        files=list((p.ROOT/"pages").glob(f"{n}_*.py"))
        if files:st.caption(f"Prior release: {files[0].stem}")
def page(n):
    st.title(NAMES[n]);st.caption(f"COASTAL-V1.0D · CH{n-400:03d}");st.warning(NOTE)
    try:
        if n<=415:terrain_tool(n)
        else:{416:curve,417:balance,418:hydraulic,419:lambda:water(419),420:lambda:water(420),421:swot,422:rainfall,423:historical,424:integrated}[n]()
    except (ValueError,OSError,KeyError,TypeError) as ex:st.error("Data unavailable or invalid: "+str(ex))

"""CH025–CH036 Streamlit page implementation. CPU maps; explicit source category."""
from pathlib import Path
from datetime import date,datetime,timezone,timedelta
import json,io
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from . import providers as p,analysis as a,imd,exports as e
D=p.DATA
NAMES={425:"Global Monsoon Monitoring",426:"Indian Monsoon Rainfall Analysis",427:"Western Ghats Orographic Rainfall",428:"Atmospheric Moisture Transport",429:"Integrated Water Vapour Monitoring",430:"Extreme Precipitation Event Analysis",431:"IMD Rainfall Data Integration",432:"Flash-Flood Research Model",433:"Urban Waterlogging Analysis",434:"Cyclone-Induced Rainfall Monitoring",435:"Compound Coastal Flooding Analysis",436:"Integrated Rainfall and Hydrology Dashboard"}
WARN="Research visualization only. No official flood/cyclone warning, site inundation or operational forecast validation."
def download(name,data):st.download_button("Download "+name,data,file_name=name)
def dfdownload(name,d):download(name,d.to_csv(index=False).encode())
def template(name):download(name,(D/"templates"/name).read_bytes())
def show(fig):st.pyplot(fig);plt.close(fig)
def metadata(obj,where):
    st.caption(f"{obj['kind']} • {where} • retrieved {obj['retrieved_utc']}")
    st.caption(f"Valid data: {obj['series'][0]['time_utc'][0]} through {obj['series'][0]['time_utc'][-1]} UTC. Requested and returned point coordinates retained.")
    if obj["interval"]=="hourly" and pd.Timestamp(obj["series"][0]["time_utc"][-1],tz="UTC")<pd.Timestamp.now(tz="UTC"):
        st.warning("Model snapshot valid window has ended. Refresh for a newer requested model run; no guarantee of timeliness.")
    with st.expander("Provider provenance"):st.write(obj["source"]);st.dataframe(pd.DataFrame([{k:z[k] for k in ("site","requested","grid","provider_elevation_m")} for z in obj["series"]]),hide_index=True)
def get(name):
    obj,where=p.read_snapshot(name);metadata(obj,where);return obj
@st.cache_data(ttl=1800,show_spinner=False)
def live_weather(marine=False,regional=False):
    return p.forecast(p.REGIONAL if regional else p.SEA if marine else p.COAST,marine=marine,moisture=regional)
@st.cache_data(ttl=86400,show_spinner=False)
def fetch_rain(site,start,end):return p.rain({site:p.GLOBAL[site]},start,end)
def weather(name,button,marine=False,regional=False):
    if st.button(button,key="fetch_"+name):
        try:st.session_state[name+"_obj"]=live_weather(marine,regional)
        except Exception as ex:st.warning("Provider unavailable: "+str(ex))
    if name+"_obj" in st.session_state:
        o=st.session_state[name+"_obj"];metadata(o,"session fetch");return o
    return get(name)
@st.cache_data
def coast():
    d=json.loads((D/"archive/natural_earth_coastlines.geojson").read_text());lines=[]
    for f in d["features"]:
        g=f["geometry"];lines.extend([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else [])
    return lines
def base_map(bounds,title):
    fig,ax=plt.subplots(figsize=(10,5.3));fig.patch.set_facecolor("#ffffff");ax.set_facecolor("#eef4f8")
    ax.add_collection(LineCollection(coast(),colors="#8595a4",lw=.65,alpha=.8))
    w,e_,s,n=bounds;ax.set(xlim=(w,e_),ylim=(s,n),xlabel="Longitude (°)",ylabel="Latitude (°)",title=title);ax.grid(alpha=.15);return fig,ax
def scatter_map(d,value,title,bounds=(-180,180,-60,75),units="",annotate=False):
    fig,ax=base_map(bounds,title);q=d.dropna(subset=[value])
    if len(q):
        s=ax.scatter(q.longitude,q.latitude,c=q[value],s=46,cmap="viridis",edgecolor="white",linewidth=.55);fig.colorbar(s,ax=ax,shrink=.8,label=units)
        if annotate:
            for z in q.itertuples():ax.annotate(z.site,(z.longitude,z.latitude),xytext=(4,4),textcoords="offset points",fontsize=7)
    else:ax.text(.5,.5,"No valid values",transform=ax.transAxes,ha="center")
    fig.tight_layout();show(fig)
def seasonal_rows(obj,months,names=None):
    rows=[]
    for z in obj["series"]:
        if names is not None and z["site"] not in names:continue
        table=a.seasonal(a.frame(z,"precipitation_sum"),months)
        if table.empty:
            year=pd.Timestamp(z["time_utc"][0]).year
            total=sum(pd.Period(f"{year}-{m:02d}").days_in_month for m in months)
            rows.append(dict(site=z["site"],latitude=z["grid"][0],longitude=z["grid"][1],rainfall_mm=np.nan,valid_days=0,expected_days=total));continue
        r=table.iloc[0]
        rows.append(dict(site=z["site"],latitude=z["grid"][0],longitude=z["grid"][1],rainfall_mm=r.complete_sum_mm,valid_days=r.valid_days,expected_days=r.expected_days))
    return pd.DataFrame(rows)
@st.cache_data(ttl=86400,show_spinner=False)
def year_rain(india,year):
    start=date(year,1,1);end=min(date(year,12,31),datetime.now(timezone.utc).date()-timedelta(days=7))
    if start>end:raise ValueError("Calendar year not available yet")
    return p.rain({k:p.GLOBAL[k] for k in p.INDIA} if india else p.GLOBAL,start,end)
def global_monsoon(india=False):
    object_key="monsoon_object_india" if india else "monsoon_object_global"
    mode=st.radio("Rainfall archive",["Saved 2025 samples","Fetch historical calendar year"],horizontal=True,key="monsoon_source")
    if mode=="Saved 2025 samples":obj=get("global_rainfall")
    else:
        year=st.number_input("Calendar year",min_value=1940,max_value=datetime.now(timezone.utc).year,value=2025,step=1)
        if st.button("Fetch calendar year",key="fetch_monsoon_year"):
            try:st.session_state[object_key]=year_rain(india,int(year))
            except Exception as ex:st.warning("Provider unavailable: "+str(ex))
        obj=st.session_state.get(object_key)
        if obj is None:return
        metadata(obj,"session fetch")
    names=p.INDIA if india else [z["site"] for z in obj["series"]]
    st.info("ERA5 precipitation is total precipitation (includes snowfall water equivalent where present). Fixed regional point samples, not area-weighted monsoon extent or an onset/withdrawal detection algorithm. Monthly seasons differ by region.")
    if india:
        label=st.radio("Calendar period",["June–September","October–December","Annual"],horizontal=True);months={"June–September":[6,7,8,9],"October–December":[10,11,12],"Annual":list(range(1,13))}[label]
    else:
        month=st.selectbox("Calendar month",["Annual"]+list(range(1,13)));months=list(range(1,13)) if month=="Annual" else [month];label=str(month)
    d=seasonal_rows(obj,months,names)
    scatter_map(d,"rainfall_mm",f"ERA5 point rainfall totals • {label}",(65,100,5,37) if india else (-180,180,-55,70),"mm",india)
    st.dataframe(d,hide_index=True);dfdownload("regional_rainfall_totals.csv",d)
    site=st.selectbox("Monthly point series",names);z=next(z for z in obj["series"] if z["site"]==site);m=a.monthly(a.frame(z,"precipitation_sum"));st.bar_chart(m,x="time_utc",y="rainfall_mm");dfdownload("monthly_rainfall.csv",m)
    download("monsoon_point_totals.kmz",e.points(d,"ERA5 calendar-period point rainfall","ERA5 point samples; "+label+"; returned dates "+obj["series"][0]["time_utc"][0]+" to "+obj["series"][0]["time_utc"][-1]+"; "+obj["source"],"rainfall_mm","mm"))
def ghats():
    obj=get("ghats_transect")
    st.info("West-to-east grid-point transect near 12.94°N. Elevation is API-returned metadata, not a high-resolution surveyed terrain profile; association is not causal orographic attribution.")
    period=st.radio("Period",["June–September","Annual","October–December"]);d=a.transect(obj,{"June–September":[6,7,8,9],"Annual":list(range(1,13)),"October–December":[10,11,12]}[period])
    fig,axs=plt.subplots(2,1,figsize=(9,5.5),sharex=True);axs[0].plot(d.longitude,d.rainfall_mm,"o-",color="#137d9e");axs[0].set(ylabel="Rainfall (mm)",title=period+" • ERA5 2025 point totals");axs[1].plot(d.longitude,d.provider_elevation_m,"o-",color="#8b612b");axs[1].set(ylabel="Provider elevation (m)",xlabel="Returned grid longitude (°E)");fig.tight_layout();show(fig)
    st.dataframe(d,hide_index=True);dfdownload("ghats_transect.csv",d);download("ghats_point_rainfall.kmz",e.points(d,"Western Ghats point transect","ERA5 2025 model point samples; "+period,"rainfall_mm","mm"))
def atmospheric(vapour=False):
    obj=weather("regional_moisture","Fetch regional GFS model data",regional=True)
    d=a.partial_transport(obj);hours=sorted(d.time_utc.astype(str).unique());chosen=st.selectbox("Model valid UTC",hours);z=d[d.time_utc.astype(str)==chosen].copy()
    if vapour:
        st.info("Total column integrated water vapour (kg/m²) is available directly from the model. This is atmospheric water content, not rainfall accumulation. The partial-layer water amount is a separate estimate.")
        scatter_map(z,"tcwv_kg_m2","Model total-column integrated water vapour",(66,86,5,24),"kg/m²")
        val="tcwv_kg_m2";unit="kg/m²";title="GFS total-column integrated water vapour"
    else:
        st.info("Partial 500–850 hPa moisture transport derived from pressure-level model temperature, RH and winds using q approximation and trapezoidal integration. Below-surface levels excluded. Not full-column IVT.")
        fig,ax=base_map((66,86,5,24),"Partial-layer moisture transport")
        q=z.dropna(subset=["partial_east_kg_m_s","partial_north_kg_m_s"]);u=q.partial_east_kg_m_s;v=q.partial_north_kg_m_s
        if len(q):
            ar=ax.quiver(q.longitude,q.latitude,u,v,q.partial_magnitude_kg_m_s,cmap="plasma",angles="uv",scale_units="width",scale=1700);fig.colorbar(ar,ax=ax,shrink=.8,label="kg m⁻¹ s⁻¹")
        fig.tight_layout();show(fig);val="partial_magnitude_kg_m_s";unit="kg m⁻¹ s⁻¹";title="GFS partial-layer moisture transport"
        download("partial_moisture_vectors.kmz",e.vectors(z,title,obj["source"]+"; valid "+chosen))
    site=st.selectbox("Point time-series",list(d.site.unique()));st.line_chart(d[d.site==site],x="time_utc",y=val);st.dataframe(z,hide_index=True);dfdownload("model_moisture_selected.csv",z)
    download("atmospheric_point_samples.kmz",e.points(z,title,obj["source"],val,unit))
def extreme():
    st.info("Empirical sample statistics and consecutive threshold runs; do not interpret as flood probability or return period.")
    site=st.selectbox("Site",list(p.GLOBAL));mode=st.radio("Source",["Bundled 2025","Fetch archive"])
    if mode=="Fetch archive":
        start=st.date_input("Start UTC",date(2025,1,1));end=st.date_input("End UTC",date(2025,12,31))
        if st.button("Fetch daily ERA5"):
            try:st.session_state["extreme_source"]=fetch_rain(site,start,end)
            except Exception as ex:st.warning("Provider unavailable: "+str(ex))
        obj=st.session_state.get("extreme_source")
        if obj is None:return
        metadata(obj,"session fetch");z=obj["series"][0]
        st.caption("Returned point: "+z["site"])
    else:obj=get("global_rainfall");z=next(q for q in obj["series"] if q["site"]==site)
    cut=st.slider("Descriptive daily threshold (mm)",1,300,50);w=st.slider("Rolling window (days)",1,30,3);d,stats,events=a.extremes(a.frame(z,"precipitation_sum"),cut,w)
    st.table(pd.DataFrame([stats]));st.line_chart(d,x="time_utc",y=["precipitation_sum","rolling_mm"]);st.dataframe(events,hide_index=True);dfdownload("extreme_daily_series.csv",d);dfdownload("threshold_runs.csv",events)
def imd_page():
    st.info("Download authorized IMD daily gridded rainfall separately from the official source. This package does not redistribute IMD measurements. Import a normalized daily CSV or supported NetCDF date slice.")
    st.link_button("IMD 0.25° daily rainfall NetCDF portal","https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html");template("imd_grid_template.csv")
    up=st.file_uploader("Authorized IMD data (.csv or .nc)",type=["csv","nc","nc4"]);provenance=st.text_input("Product, year, source, accumulation date convention and permission")
    if up is None:return
    if not provenance.strip():st.warning("Provide data provenance and date convention.");return
    raw=up.getvalue()
    if up.name.lower().endswith(".csv"):
        day=st.date_input("Product date label",date(2025,7,1));d=imd.csv_grid(raw);label=str(day)
    else:
        inv=imd.inventory(raw);st.dataframe(inv,hide_index=True);vars=[x["name"] for x in inv]
        def choose(label,default):
            idx=next((i for i,k in enumerate(vars) if k.lower() in default),0);return st.selectbox(label,vars,index=idx)
        v=choose("Rain variable",("rainfall","rain","rf"));lat=choose("Latitude variable",("latitude","lat"));lon=choose("Longitude variable",("longitude","lon"));time=choose("Time variable",("time",));shape=next(q["shape"] for q in inv if q["name"]==time);idx=st.number_input("Time index",min_value=0,max_value=max(0,int(shape[0])-1) if shape else 0,step=1);stride=st.slider("Read every nth coordinate",1,20,1)
        d,label,m=imd.nc_grid(raw,v,lat,lon,time,int(idx),stride);st.json(m)
    st.caption("User-supplied data (not independently verified): "+provenance+" | product date label "+label)
    scatter_map(d,"rain_mm","Imported rainfall • "+label,(65,100,5,39),"mm")
    st.dataframe(d,hide_index=True);dfdownload("imd_selected_grid.csv",d)
    n=max(1,int(np.ceil(len(d)/2000)));download("imd_grid_samples.kmz",e.points(d.iloc[::n],"IMD user-import samples",provenance+" | product date "+label+f" | export stride {n}","rain_mm","mm"))
def scenario(urban=False):
    st.info("Uncalibrated volume-balance sensitivity exercise, not prediction for an actual catchment, street, dam or drainage system.")
    mode=st.radio("Rainfall forcing",["Illustrative synthetic pulse","Upload hourly CSV","Archived coastal model sample"])
    template("hourly_rain_template.csv")
    if mode=="Upload hourly CSV":
        up=st.file_uploader("Normalized hourly CSV, UTC",type=["csv"])
        if up is None:return
        if len(up.getvalue())>1_000_000:raise ValueError("CSV limit 1 MB")
        d=pd.read_csv(io.BytesIO(up.getvalue()),nrows=745);st.caption("User-supplied interval rainfall")
    elif mode=="Archived coastal model sample":
        obj=get("coastal_weather");d=a.frame(obj["series"][0],"precipitation").rename(columns={"precipitation":"rain_mm"});st.caption("Model point forcing inserted into a generic reference model; no actual flood prediction.")
    else:
        d=pd.read_csv(D/"templates/hourly_rain_template.csv");st.caption("SYNTHETIC example rainfall, not weather observation.")
    if urban:
        imp=st.slider("Impervious fraction",0.,1.,.7,.05);loss=st.slider("Pervious loss (mm/h)",0.,30.,5.);drain=st.slider("Area-equivalent drainage capacity (mm/h)",0.,80.,12.);cap=st.slider("Hypothetical storage capacity (mm over whole area)",0.,100.,25.)
        out=a.waterlogging_reference(d,imp,loss,drain,cap);st.line_chart(out,x="time_utc",y=["rain_mm","storage_equivalent_mm","overflow_mm"]);st.caption("Stored depth is a catchment-area-equivalent volume, not street water depth.")
    else:
        area=st.number_input("Generic response area (km²)",.1,1000.,20.);loss=st.slider("Constant rainfall loss (mm/h)",0.,50.,5.);tau=st.slider("Conceptual recession time (hours)",.25,24.,3.,.25);out=a.runoff_reference(d,area,loss,tau)
        st.line_chart(out,x="time_utc",y="reference_discharge_m3s");st.caption("Calculated idealized reference outflow; not identified observed river discharge.")
    st.dataframe(out,hide_index=True);dfdownload("scenario_water_balance.csv",out)
def cyclone():
    obj=get("fengal_rainfall");st.info("FENGAL 2024 retrospective example: archived NOAA IBTrACS track samples aligned with same UTC-day ERA5 point precipitation. Radius-based spatial coincidence is not cyclone precipitation attribution.")
    track=pd.read_csv(D/"archive/ibtracs_NI_2015_2024.csv");track=track[(track.NAME=="FENGAL")&(track.TRACK_TYPE=="main")].dropna(subset=["LAT","LON"]).sort_values("ISO_TIME")
    site=st.selectbox("ERA5 point",list(p.CYCLONE));z=next(q for q in obj["series"] if q["site"]==site);r=st.slider("Descriptive distance radius (km)",50,1000,300,50);d=a.cyclone_rain(track,z,r)
    fig,ax=base_map((70,92,0,18),"FENGAL sampled best track and ERA5 point");ax.plot(track.LON,track.LAT,".-",color="#b54c37",lw=1.5);ax.scatter(z["grid"][1],z["grid"][0],s=85,c="#106b9b",marker="D",label=site);ax.legend();fig.tight_layout();show(fig)
    st.line_chart(d,x="time_utc",y="precipitation_sum");st.dataframe(d,hide_index=True);dfdownload("fengal_rain_track_coincidence.csv",d)
    tr=track.rename(columns={"LAT":"latitude","LON":"longitude","ISO_TIME":"time_utc","NAME":"site"}).copy();tr["track_sample"]=np.arange(len(tr));download("fengal_best_track_samples.kmz",e.points(tr,"Archived IBTrACS FENGAL track points","NOAA IBTrACS v4r01 North Indian basin archive; sample order, not forecast","track_sample","index"))
def compound():
    st.info("Coastal rainfall model point and offshore sea-level relative to MSL model point. Exact UTC-hour overlap only. No additive flood level calculation, joint return period, hydraulic coupling, or hazard warning.")
    w=weather("coastal_weather","Fetch coastal rainfall");m=weather("coastal_marine","Fetch offshore marine forecast",marine=True);r=st.slider("Rain threshold per hourly interval (mm)",0.,100.,10.);l=st.slider("Sea-level threshold (m above model MSL)",-1.,3.,.5,.05)
    d=a.compound(w["series"][0],m["series"][0],r,l);st.write(f"Matched UTC hours: {len(d)} • valid paired hours: {int(d.paired_valid.sum())} • joint descriptive threshold exceedances: {int(d.joint_threshold_exceedance.fillna(False).sum())}")
    if d.empty:st.warning("No overlapping valid time axis. Refresh both sources together.");return
    st.line_chart(d,x="time_utc",y="rain_mm");st.line_chart(d,x="time_utc",y=["sea_level_height_msl","wave_height"]);st.caption("Wave height is a separate quantity, not added to sea-level height.");st.dataframe(d,hide_index=True);dfdownload("paired_coastal_model_hours.csv",d)
def dashboard():
    st.metric("V1.0E research modules",12);st.write("Monsoon, atmospheric moisture, coastal hydrology and historical cyclone context.")
    rows=[]
    for k in sorted(p.NAMES):
        try:o,where=p.read_snapshot(k);rows.append(dict(dataset=k,status=where,points=len(o["series"]),records=sum(len(q["time_utc"]) for q in o["series"]),retrieved_utc=o["retrieved_utc"],last_valid=o["series"][0]["time_utc"][-1]))
        except Exception as ex:rows.append(dict(dataset=k,status=str(ex)))
    st.dataframe(rows,hide_index=True)
    for folder in ("archive","latest"):
        f=D/folder/"refresh_status.json"
        if f.exists():
            with st.expander(folder+" refresh results"):st.json(json.loads(f.read_text()))
    st.caption("IMD measured grid: authorized upload required. Prior GloFAS, watershed data and satellite catalogue tools remain in the cumulative application.")
    st.subheader("Available modules")
    for n,name in NAMES.items():
        if n!=436:st.write(f"{n} — {name}")
def page(n):
    st.title(NAMES[n]);st.caption(f"COASTAL-V1.0E • CH{n-400:03d}");st.warning(WARN)
    try:
        {425:lambda:global_monsoon(),426:lambda:global_monsoon(True),427:ghats,428:lambda:atmospheric(False),429:lambda:atmospheric(True),430:extreme,431:imd_page,432:lambda:scenario(False),433:lambda:scenario(True),434:cyclone,435:compound,436:dashboard}[n]()
    except (ValueError,KeyError,OSError,TypeError,ImportError,RuntimeError) as ex:st.error("Input or provider data unavailable: "+str(ex))

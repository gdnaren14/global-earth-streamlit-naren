"""Twelve research/education pages using CPU-rendered geographic graphics."""
from pathlib import Path
import io,json
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm,ListedColormap
from . import providers as p,analysis as a,exports as e
TITLES={449:"Global ocean current circulation",450:"Arabian Sea surface currents",451:"Bay of Bengal surface currents",452:"Somali Current",453:"Indian Ocean equatorial currents",454:"Coastal upwelling diagnostic",455:"Ocean eddy candidates",456:"Sea-level anomalies",457:"Marine heatwaves",458:"Ocean salinity analysis",459:"Coastal extreme water levels",460:"Integrated ocean dynamics dashboard"}
REGION={449:"Global",450:"Arabian Sea",451:"Bay of Bengal",452:"Somali Current",453:"Equatorial Indian Ocean"}
MAPBOX={"Global":(-180,180,-78,78),"Arabian Sea":(48,78,4,26),"Bay of Bengal":(80,100,4,25),"Somali Current":(43,59,-4,13),"Equatorial Indian Ocean":(45,105,-5,5),"Northern Indian Ocean":(40,105,-20,30)}
@st.cache_data(ttl=600,show_spinner=False)
def cached(name):return p.load(name)
@st.cache_data(show_spinner=False)
def coastlines():return json.loads((p.DATA/"archive/natural_earth_coastlines.geojson").read_text())["features"]
def get(name,optional=False):
    try:o,where=cached(name)
    except (OSError,ValueError) as ex:
        if optional:return None,None
        st.warning(f"{name} unavailable: {ex}");st.stop()
    d=pd.DataFrame(o["rows"])
    st.caption(f"{where} • {o['kind']} • reference/valid time {d.time.min()} to {d.time.max()} • retrieved {o['retrieved_utc']}")
    if name in ("currents","coastal") and pd.Timestamp(d.time.max(),tz="UTC")<pd.Timestamp.now(tz="UTC"):st.warning("Forecast validity ended; this is an archived model forecast.")
    if name in ("sla","mhw","salinity") and (pd.Timestamp.now(tz="UTC")-pd.to_datetime(d.time.max(),utc=True)).days>14:st.warning("Published analysis is older than 14 days; not a current field.")
    with st.expander("Data source and quality metadata"):
        st.write(o["source"]);st.json({k:v for k,v in o.items() if k not in ("rows","eddy_candidates","source")})
    return d,o
def mapbase(box,title):
    fig,ax=plt.subplots(figsize=(10,5.2),layout="constrained")
    ax.set_facecolor("#edf5f8");w,e,s,n=box
    for f in coastlines():
        g=f["geometry"];lines=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []
        for line in lines:
            xy=np.asarray(line)
            if xy[:,0].max()<w or xy[:,0].min()>e or xy[:,1].max()<s or xy[:,1].min()>n:continue
            # Do not draw a dateline-spanning straight segment.
            parts=np.split(xy,np.where(abs(np.diff(xy[:,0]))>180)[0]+1)
            for part in parts:
                if len(part)>1:ax.plot(part[:,0],part[:,1],color="#73808b",lw=.5,zorder=1)
    ax.set(xlim=(w,e),ylim=(s,n),xlabel="Longitude (°)",ylabel="Latitude (°)",title=title,aspect="equal");ax.grid(alpha=.18);return fig,ax
def show(fig):st.pyplot(fig,use_container_width=True);plt.close(fig)
def scalar_map(d,col,unit,box,title,cmap="viridis",**kwargs):
    fig,ax=mapbase(box,title)
    sc=ax.scatter(d.lon,d.lat,c=d[col],s=20 if box[1]-box[0]>100 else 35,cmap=cmap,linewidths=0,zorder=2,**kwargs)
    fig.colorbar(sc,ax=ax,label=unit,shrink=.8);show(fig)
def export(d,o,field,unit,key,vector=False,scale=1):
    if d.empty:return
    st.download_button("Download values CSV",d.to_csv(index=False).encode(),file_name=key+".csv",mime="text/csv",key=key+"csv")
    st.download_button("Download Google Earth KMZ",e.build(key,o["kind"]+"; "+str(o["source"]),d.to_dict("records"),field,unit,vector,scale),file_name=key+".kmz",mime="application/vnd.google-earth.kmz",key=key+"kmz")
def region_grid(d,n):return d[d.grid==("global" if n=="Global" else "regional")]
def current_page(n):
    reg=REGION[n];box=MAPBOX[reg];key=f"current{n}"
    source=st.radio("Current dataset",["NOAA gridded geostrophic currents","Open-Meteo marine model forecast"],horizontal=True,index=0 if n==449 else 1)
    if source.startswith("NOAA"):
        d,o=get("sla");q=a.region(region_grid(d,reg),reg).dropna(subset=["u_m_s","v_m_s"]).copy()
        q["u"]=q.u_m_s;q["v"]=q.v_m_s;q["speed_m_s"]=a.speed(q.u,q.v)
        st.caption("Altimetry-derived absolute geostrophic velocities supplied as ugos/vgos. These exclude ageostrophic drift; do not treat as total currents. Sampled 4° globally and 0.5° regionally.")
        if n==453:st.info("Near-equatorial geostrophic balance requires special treatment. Prefer the separate marine model for total surface-current context.")
    else:
        d,o=get("currents");d=a.region(d,reg,requested=True)
        if d.empty:st.warning("No model samples");return
        t=st.select_slider("Forecast valid time (UTC)",options=sorted(d.time.unique()))
        q=d[d.time==t].dropna(subset=["ocean_current_velocity","ocean_current_direction"]).copy()
        q["speed_m_s"]=q.ocean_current_velocity;q["u"],q["v"]=a.to_uv(q.speed_m_s,q.ocean_current_direction)
        st.caption("Model surface current includes Eulerian current, wave and tidal contributions. Heading is direction TO. Missing current values omitted. Forecast model, not measurements.")
    if q.empty:st.warning("No valid velocity cells for this selection");return
    st.metric("Valid current samples",len(q));st.metric("Median speed (m/s)",f"{q.speed_m_s.median():.3f}")
    fig,ax=mapbase(box,reg+" • current vectors")
    # Show a legible subset of dense satellite-derived vectors; CSV retains full selection.
    if source.startswith("NOAA") and n!=449:
        yy=sorted(q.lat.unique());xx=sorted(q.lon.unique());showq=q[q.lat.isin(yy[::3])&q.lon.isin(xx[::3])]
    else:showq=q
    if not showq.empty:
        sc=ax.quiver(showq.lon,showq.lat,showq.u,showq.v,showq.speed_m_s,cmap="viridis",angles="xy",scale_units="xy",scale=.18 if n==449 else .8,width=.003)
        fig.colorbar(sc,ax=ax,label="m/s",shrink=.7)
    show(fig);st.caption("Arrows indicate direction and speed using a visual scale; they are not trajectories or routing instructions.")
    st.dataframe(q[["time","lat","lon","u","v","speed_m_s"]].head(300),hide_index=True)
    export(q,o,"speed_m_s","m/s",key,True,4 if n==449 else 1)
def upwelling():
    d,o=get("upwelling");q=a.thermal_contrast(d.to_dict("records"))
    st.info("Paired OISST native-grid coastal/offshore SST contrast. A cooler coastal sample can be consistent with upwelling but does not prove vertical circulation; advection, mixing and weather also matter.")
    day=st.selectbox("Historical analysis day",sorted(d.time.unique()));s=q[q.time==day];pts=d[d.time==day]
    fig,ax=plt.subplots(figsize=(9,4),layout="constrained");ax.barh(s.site,s.offshore_minus_coast_C,color=["#118aa1" if v>=0 else "#db8a49" for v in s.offshore_minus_coast_C]);ax.axvline(0,color="#64748b");ax.set(xlabel="Offshore minus coastal SST (°C)",title=day);show(fig)
    fig,ax=mapbase((43,80,0,23),"Paired native OISST locations")
    for site,g in pts.groupby("site"):
        if len(g)==2:ax.plot(g.lon,g.lat,"o-",lw=1.3,label=site)
    ax.legend(fontsize=7,loc="upper left");show(fig)
    st.dataframe(s,hide_index=True);st.dataframe(pts,hide_index=True)
    export(pts,o,"sst_C","°C","upwelling_sst")
def eddies():
    d,o=get("sla");q=d[d.grid=="regional"]
    candidates=pd.DataFrame(o.get("eddy_candidates",[]))
    if candidates.empty:st.info("No local extrema satisfy the strict native-grid criteria.");return
    thr=st.slider("Minimum surrounding-ring relief (m)",.008,.12,.02,.004);z=candidates[candidates.ring_relief_m>=thr]
    st.metric("Height-extremum candidates",len(z))
    st.info("Screening only: unique high/low in a 9×9 native SLA-cell window, complete wet neighborhood, outer ring lower/higher by selected relief; excludes ±3° latitude. This is not validated eddy identification, rotation classification or tracking.")
    fig,ax=mapbase(MAPBOX["Northern Indian Ocean"],"Daily SLA field and height extrema")
    lim=max(.1,float(q.sla_m.abs().max()));sc=ax.scatter(q.lon,q.lat,c=q.sla_m,cmap="coolwarm",vmin=-lim,vmax=lim,s=18)
    for typ,color,marker in [("high","#772b20","^"),("low","#12285a","v")]:
        g=z[z.kind==typ];ax.scatter(g.lon,g.lat,s=58,marker=marker,facecolors="none",edgecolors=color,label=typ,zorder=3)
    fig.colorbar(sc,ax=ax,label="SLA (m)",shrink=.8);ax.legend();show(fig);st.dataframe(z,hide_index=True)
    export(z,o,"ring_relief_m","m","eddy_candidates")
def sla_page():
    d,o=get("sla");region=st.radio("Map coverage",["Northern Indian Ocean","Global"],horizontal=True)
    q=d[d.grid==("global" if region=="Global" else "regional")];lim=max(.1,float(q.sla_m.abs().max()))
    st.metric("Valid sampled cells",len(q));st.caption("SLA is the provider's satellite-altimetry-based anomaly field. It is not instantaneous height relative to local tide datum or a coastal inundation depth.")
    scalar_map(q,"sla_m","SLA (m)",MAPBOX[region],"Daily mapped sea-level anomaly","coolwarm",vmin=-lim,vmax=lim)
    export(q,o,"sla_m","m","sea_level_anomaly")
def mhw_page():
    d,o=get("mhw");region=st.radio("Map coverage",["Northern Indian Ocean","Global"],horizontal=True);q=d[d.grid==("global" if region=="Global" else "regional")].copy()
    days=sorted(q.time.unique());t=st.selectbox("Available daily reference time",days,index=len(days)-1);x=q[q.time==t]
    st.metric("Positive-category samples",int((x.category>0).sum()))
    colors=ListedColormap(["#b9d7e9","#f5e8a4","#edc15f","#ef8950","#ce3a3a","#831f52"])
    norm=BoundaryNorm(np.arange(-.5,6.5,1),6)
    scalar_map(x,"category","Daily category 0–5",MAPBOX[region],"NOAA CRW marine heatwave category",colors,norm=norm)
    st.caption("0 below threshold; 1 moderate, 2 strong, 3 severe, 4 extreme, 5 beyond extreme. Daily categories are not by themselves five-day marine heatwave events.")
    latest=pd.Timestamp(days[-1]);available={pd.Timestamp(v).date() for v in days}
    complete=all((latest-pd.Timedelta(days=i)).date() in available for i in range(5))
    if complete:
        k=a.persistent_categories(q.to_dict("records"));st.metric("Sampled cells with at least 5 consecutive positive days",int(k.at_least_5_days.sum()))
        st.caption("Lower-bound latest-day streak; missing/masked pixel breaks run. Not full event duration or official event catalogue.")
        if st.checkbox("Show latest five-day persistence screening map"):
            keep=k[k.at_least_5_days]
            if keep.empty:st.info("No sampled cells meet this criterion.")
            else:
                scalar_map(keep,"positive_streak_days","Consecutive positive days",MAPBOX[region],"Latest-day five-or-more-day positive-category streak","plasma",vmin=5,vmax=max(7,int(keep.positive_streak_days.max())))
                export(keep,o,"positive_streak_days","days","marine_heatwave_streak")
    else:st.warning("The available daily archive has gaps in the latest five days. Persistence is not established; missing days are not treated as zero heatwave conditions.")
    count=x.category.value_counts().sort_index().rename_axis("category").reset_index(name="sample_count");st.dataframe(count,hide_index=True)
    export(x,o,"category","category","marine_heatwave")
def salinity_page():
    mode=st.radio("Data selection",["WOA climatology","Latest validated SMAP composite","Authorized CSV import"],horizontal=True)
    if mode=="Authorized CSV import":
        st.info("Upload authorized practical-salinity samples normalized from Copernicus, Argo or other measured/model source. Values are treated as user supplied, not independently verified.")
        st.download_button("Download salinity CSV template",(p.DATA/"salinity_template.csv").read_bytes(),"salinity_template.csv","text/csv")
        f=st.file_uploader("Salinity CSV (max 4 MB)",type=["csv"])
        if not f:return
        d=a.salinity_csv(f.getvalue());t=st.selectbox("Reference UTC",sorted(d.time.unique()));q=d[d.time==t]
        o={"kind":"User-supplied practical salinity","source":list(q.source.unique())}
        scalar_map(q,"salinity","Practical salinity (unitless)",MAPBOX["Global"],"Imported ocean salinity","viridis",vmin=25,vmax=38)
        st.dataframe(q.head(300),hide_index=True);export(q,o,"salinity","practical salinity","imported_salinity");return
    if mode=="Latest validated SMAP composite":
        d,o=get("salinity",True)
        if d is None:
            st.warning("Live SMAP unavailable: attempted file had invalid time metadata. Refresh after upstream correction or use WOA climatology.");return
    else:
        d,o=get("salinity_climatology");st.info("WOA23 December 1991–2020 near-surface climate normal; returned depth 1.25 m, not today's salinity. Global context limited to supplied latitudes ~60°S–60°N.")
    region=st.radio("Region",["Northern Indian Ocean","Global"],horizontal=True);q=d[d.grid==("global" if region=="Global" else "regional")]
    st.metric("Valid grid samples",len(q));scalar_map(q,"salinity","Practical salinity (unitless)",MAPBOX[region],"Ocean practical salinity","viridis",vmin=25,vmax=38)
    st.caption("Color limits 25–38 for comparison; values outside remain in CSV and appear at end colors.")
    export(q,o,"salinity","practical salinity","sea_surface_salinity")
def coastal():
    d,o=get("coastal");site=st.selectbox("Offshore location",sorted(d.site.unique()));q=d[d.site==site].copy()
    threshold=st.slider("Research display threshold relative to global MSL (m)",-2.0,3.0,.5,.1)
    summary,runs=a.summarize_water(q.to_dict("records"),threshold)
    if not summary:st.warning("No valid sea level estimates.");return
    st.metric("Highest supplied model level (m MSL)",f"{summary['peak_m']:.3f}")
    st.caption("At "+summary["peak_utc"]+" UTC; finite 5-day forecast-window maximum, not a return-period extreme or official alert.")
    st.metric("Above-threshold hourly samples",summary["above_samples"])
    t=pd.to_datetime(q.time,utc=True);fig,axes=plt.subplots(2,1,figsize=(10,5),sharex=True,layout="constrained")
    axes[0].plot(t,q.sea_level_height_msl,label="Model sea level",c="#147e99");axes[0].axhline(threshold,ls="--",color="#bb603c",label="Display threshold");axes[0].set_ylabel("m global MSL");axes[0].legend()
    axes[1].plot(t,q.wave_height,label="Significant wave height",color="#426aaf");axes[1].set_ylabel("Wave height (m)");axes[1].set_xlabel("UTC valid time")
    show(fig);st.dataframe(runs,hide_index=True)
    st.warning("Not a tide gauge, local chart datum, inundation forecast or navigation tool. Do not add the inverse-barometer height again: it is already included. No storm-surge/flood-depth claim. Follow official coastal warnings.")
    qq=q.dropna(subset=["sea_level_height_msl"])
    export(qq,o,"sea_level_height_msl","m global MSL","coastal_water_level")
def dashboard():
    st.write("Public ocean analyses, sparse marine model forecasts and historical research diagnostics.")
    if st.button("Refresh public ocean datasets",type="primary"):
        with st.spinner("Retrieving validated public data (may take several minutes)."):
            status=p.refresh();cached.clear()
        st.json(status)
    data=[]
    for name in p.NAMES+("salinity_climatology",):
        try:
            obj,where=cached(name);d=pd.DataFrame(obj["rows"]);data.append(dict(dataset=name,count=len(d),reference_start=d.time.min(),reference_end=d.time.max(),storage=where,retrieved=obj["retrieved_utc"]))
        except (OSError,ValueError) as ex:data.append(dict(dataset=name,storage=str(ex)))
    st.dataframe(data,hide_index=True)
    for path in (p.DATA/"latest/refresh_status.json",p.DATA/"archive/refresh_status.json"):
        if path.exists():
            with st.expander(path.parent.name+" acquisition report"):st.json(json.loads(path.read_text()))
    st.markdown("[NOAA RADS SLA](https://coastwatch.noaa.gov/data/pub0015/coastwatch/rads/sla/) · [NOAA CRW MHW](https://coralreefwatch.noaa.gov/product/marine_heatwave/) · [WOA 2023](https://www.ncei.noaa.gov/access/world-ocean-atlas-2023/) · [Open-Meteo Marine](https://open-meteo.com/en/docs/marine-weather-api) · [Copernicus Marine physics](https://data.marine.copernicus.eu/product/GLOBAL_ANALYSISFORECAST_PHY_001_024/description)")
    st.caption("Do not combine these datasets into a navigation, disaster likelihood or evacuation score. Model, reference and valid timestamps have different meanings.")
def page(n):
    st.title(TITLES[n]);st.caption("COASTAL-V1.0G · Research digital twin · CPU maps, no WebGL")
    try:
        if n in REGION:current_page(n)
        else:{454:upwelling,455:eddies,456:sla_page,457:mhw_page,458:salinity_page,459:coastal,460:dashboard}[n]()
    except (ValueError,KeyError,OSError) as ex:st.warning(f"Dataset/analysis unavailable: {ex}")

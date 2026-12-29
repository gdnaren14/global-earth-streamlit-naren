"""CPU-based Streamlit pages CH037–CH048."""
import io,json
from pathlib import Path
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from . import providers as p,analysis as a,exports as e
TITLES={437:"ENSO Niño 3.4 climate index",438:"Indian Ocean Dipole",439:"Madden–Julian Oscillation",440:"Arabian Sea surface temperature",441:"Bay of Bengal surface temperature",442:"Ocean heat content profiles",443:"Ocean evaporation estimate",444:"Ocean surface wind circulation",445:"SST and rainfall correlation",446:"Seasonal ocean–atmosphere climatology",447:"Cyclone environmental conditions — Fengal",448:"Climate teleconnections dashboard"}
@st.cache_data(ttl=600,show_spinner=False)
def cached(name):return p.load(name)
def get(name):
    try:
        obj,where=cached(name)
    except (OSError,ValueError) as ex:
        st.warning(f"{name}: {ex}. Run the refresh workflow or upload an authorized dataset.");st.stop()
    rows=obj["rows"];d=pd.DataFrame(rows)
    st.caption(f"{where} snapshot • {obj['kind']} • source valid time {d.time.min()} to {d.time.max()} • retrieved {obj['retrieved_utc']}")
    if name in ("nino","dmi") and (pd.Timestamp.now(tz="UTC")-pd.Timestamp(d.time.max(),tz="UTC")).days>90:
        st.warning("The supplied monthly index ends more than 90 days ago. Check the source for newer months.")
    if name in ("weather","marine") and pd.Timestamp(d.time.max(),tz="UTC")<pd.Timestamp.now(tz="UTC"):
        st.warning("Forecast validity has ended; these are archived forecasts, not current conditions.")
    with st.expander("Data provenance"):
        st.write(obj["source"]);st.write("Source SHA-256",obj.get("source_sha256") or "Multiple source files — see metadata");st.json({k:v for k,v in obj.items() if k not in ("rows","source","kind","retrieved_utc","source_sha256")})
    return d,obj
def draw(fig):
    st.pyplot(fig,use_container_width=True);plt.close(fig)
def download(name,b):st.download_button("Download "+name,b,file_name=name,mime="application/vnd.google-earth.kmz",key=name)
def base_map(bounds,title):
    fig,ax=plt.subplots(figsize=(10,5.5),layout="constrained")
    ax.set_facecolor("#edf5f8");fig.patch.set_facecolor("white")
    coast=json.loads((p.DATA/"archive/natural_earth_coastlines.geojson").read_text())
    for f in coast["features"]:
        g=f["geometry"];lines=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []
        for line in lines:
            xy=np.asarray(line)
            if xy[:,0].max()<bounds[0] or xy[:,0].min()>bounds[1] or xy[:,1].max()<bounds[2] or xy[:,1].min()>bounds[3]:continue
            ax.plot(xy[:,0],xy[:,1],color="#6b7b83",lw=.6,zorder=1)
    ax.set(xlim=bounds[:2],ylim=bounds[2:],xlabel="Longitude (°E)",ylabel="Latitude (°N)",title=title);ax.grid(alpha=.2);return fig,ax
def map_scalar(d,value,unit,title,bounds,cmap="viridis"):
    fig,ax=base_map(bounds,title)
    s=ax.scatter(d.lon,d.lat,c=d[value],cmap=cmap,s=36,linewidths=0,zorder=2)
    fig.colorbar(s,ax=ax,label=unit,shrink=.8);draw(fig)
def index_page(name,field,unit):
    d,obj=get(name)
    y=pd.to_datetime(d.time).dt.year
    n=st.slider("History (years)",1,60,10)
    d=d[y>=y.max()-n+1].copy();d["date"]=pd.to_datetime(d.time)
    st.metric("Latest supplied monthly anomaly",f"{d.iloc[-1][field]:+.2f} {unit}",help="Not an operational phase declaration")
    fig,ax=plt.subplots(figsize=(10,3.4),layout="constrained");ax.axhline(0,color="#657789",lw=.8);ax.plot(d.date,d[field],color="#146c8b");ax.fill_between(d.date,0,d[field],where=d[field]>=0,color="#f08a58",alpha=.3);ax.fill_between(d.date,0,d[field],where=d[field]<0,color="#4d91c7",alpha=.3);ax.set(ylabel=unit);ax.grid(alpha=.2);draw(fig)
    st.dataframe(d[["time",field]].tail(24),hide_index=True)
    center=(0,-145) if name=="nino" else (0,60)
    r=d.iloc[-1].to_dict();r.update(lat=center[0],lon=center[1],site="Regional index label (not a point measurement)")
    download(f"{name}_index.kmz",e.build(name,obj["kind"]+"; regional index label only; "+obj["source"],[r],field,unit))
    st.caption("Index signals can influence monsoon probabilities, but do not guarantee regional rainfall or storm formation.")
def mjo():
    d,obj=get("rmm");n=st.slider("Trailing valid daily records",15,180,45);d=d.tail(n)
    last=d.iloc[-1]
    st.metric("Latest supplied amplitude",f"{last.amplitude:.2f}",f"Phase {int(last.phase)}",delta_color="off")
    if (pd.Timestamp.now(tz="UTC")-pd.Timestamp(last.time,tz="UTC")).days>7:st.warning("This retrieved RMM archive is not current. Use the provider link or refresh; do not interpret the last value as today.")
    fig,ax=plt.subplots(figsize=(6.3,6),layout="constrained");ax.add_patch(plt.Circle((0,0),1,fill=False,color="#6b7b83",lw=1.2))
    lim=max(3.5,max(d.rmm1.abs().max(),d.rmm2.abs().max())+.4)
    for theta in np.arange(0,360,45):
        r=np.deg2rad(theta);ax.plot([0,lim*np.cos(r)],[0,lim*np.sin(r)],ls=":",color="gray",lw=.6)
    ax.plot(d.rmm1,d.rmm2,".-",color="#167b9c");ax.scatter(last.rmm1,last.rmm2,c="#e6713d",s=90,zorder=4,label=f"{last.time} • phase {int(last.phase)}")
    ax.set(xlim=(-lim,lim),ylim=(-lim,lim),aspect="equal",xlabel="RMM1",ylabel="RMM2");ax.legend(loc="upper left");draw(fig)
    st.caption("Inside unit circle: weak amplitude convention. Provider phase numbers retained; archive processing changed in 2014.");st.dataframe(d.tail(12),hide_index=True)
def sst_page(region):
    d,obj=get("oisst");lo,hi=(48,78) if region=="Arabian Sea" else (80,100);d=d[d.lon.between(lo,hi)&d.lat.between(5,25)]
    st.metric("Valid sampled ocean cells",len(d));st.metric("Range (°C)",f"{d.sst_C.min():.1f}–{d.sst_C.max():.1f}")
    map_scalar(d,"sst_C","°C",region+" • NOAA OISST daily analysis",(lo,hi,4,26),"turbo")
    st.caption("One-degree center samples of the 0.25° analysis. Land/masked cells not filled. Values are analysis estimates, not forecast or individual sensor measurements.")
    download(region.lower().replace(" ","_")+".kmz",e.build(region,obj["kind"]+"; "+obj["source"],d.to_dict("records"),"sst_C","°C"))
    if st.checkbox("Show archived or latest marine-model forecast samples",key=region+"forecast"):
        f,fo=get("marine");f=f[f.requested_lon.between(lo,hi)]; f=f[a.distance_km(f.requested_lat,f.requested_lon,f.lat,f.lon)<=75]
        t=st.select_slider("Model valid UTC",options=sorted(f.time.unique()));q=f[f.time==t].dropna(subset=["sea_surface_temperature"])
        if not q.empty:map_scalar(q,"sea_surface_temperature","°C","Marine forecast sample points",(lo,hi,4,26),"turbo")
def profile_page():
    st.info("Upload authorized Argo/CTD temperature-depth profiles. The included example is synthetic, not measured ocean heat content. SST alone cannot determine subsurface heat content.")
    template=(p.DATA/"profile_template.csv").read_bytes()
    st.download_button("Download profile CSV template",template,"profile_template.csv","text/csv")
    demo=st.checkbox("Use clearly labeled synthetic calculation example");upload=st.file_uploader("Temperature vs depth CSV",type=["csv"])
    if not upload and not demo:return
    try:
        d=a.profile_csv(upload.getvalue() if upload else (p.DATA/"synthetic_profile.csv").read_bytes())
        name=st.selectbox("Profile",list(d.profile_id.unique()));q=d[d.profile_id==name].sort_values("depth_m")
        if q.depth_m.max()<1 or q.depth_m.min()>0:raise ValueError("Example requires coverage from surface")
        bottom=st.number_input("Bottom depth (m)",min_value=1.0,max_value=float(q.depth_m.max()),value=min(100.,float(q.depth_m.max())))
        ref=st.number_input("Reference temperature (°C)",min_value=-3.,max_value=35.,value=0.)
        h=a.heat_profile(q.depth_m,q.temperature_C,bottom,ref)
        st.metric("Layer heat relative to reference",f"{h/1e9:.3f} GJ/m²")
        st.caption(f"Source: {q.source.iloc[0]} • {q.time_utc.iloc[0]} • constant rho=1025 kg/m³, cp=3990 J/(kg K); max sample gap 50 m. Not TCHP or a full ocean model.")
        fig,ax=plt.subplots(figsize=(6,4),layout="constrained");ax.plot(q.temperature_C,q.depth_m,"o-",color="#116a86");ax.invert_yaxis();ax.set(xlabel="Temperature (°C)",ylabel="Depth (m)");draw(fig)
        r=q.iloc[0].to_dict();r.update(time=q.time_utc.iloc[0].isoformat(),heat_GJ_m2=h/1e9,site=str(name))
        if upload and not demo:download("imported_profile_heat.kmz",e.build("User-supplied layer heat",str(q.source.iloc[0])+f"; 0–{bottom}m relative to {ref}°C",[r],"heat_GJ_m2","GJ/m²"))
    except (ValueError,KeyError) as ex:st.warning(str(ex))
def coupled_page(evap):
    w,wo=get("weather");m,mo=get("marine");d=a.coupled(w.to_dict("records"),m.to_dict("records"))
    if d.empty:st.warning("No common valid UTC times and nearby model grid points.");return
    t=st.select_slider("Forecast valid time (UTC)",options=sorted(d.time.unique()));q=d[d.time==t]
    st.caption(f"{len(q)} matched sea samples • air/sea grid separation and sea offset ≤75 km • independent model forecasts, not observations.")
    if evap:
        st.info("Neutral bulk estimate (constant transfer coefficient 0.0012), not a provider evaporation product. Negative values mean condensation-equivalent flux.")
        map_scalar(q,"evap_mm_day","mm/day equivalent","Estimated ocean evaporation",(48,100,4,26),"coolwarm")
        field,unit="evap_mm_day","mm/day equivalent"
    else:
        fig,ax=base_map((48,100,4,26),"10 m model winds at matched offshore locations")
        h=ax.quiver(q.lon,q.lat,q.u,q.v,q.wind_speed_10m,cmap="viridis",angles="xy",scale_units="xy",scale=2.8,width=.005,zorder=3);fig.colorbar(h,ax=ax,label="m/s");draw(fig)
        field,unit="wind_speed_10m","m/s"
    q=q.copy()
    st.dataframe(q[["site","time","lat","lon","separation_km",field]],hide_index=True)
    download(("bulk_evaporation" if evap else "wind_vectors")+".kmz",e.build("Model-derived "+field,wo["kind"]+"; "+mo["kind"]+"; "+wo["source"]+"; "+mo["source"],q.to_dict("records"),field,unit,vector=not evap))
def history_page(clim):
    s,so=get("ersst_history");r,ro=get("rain_history")
    site=st.selectbox("Paired ocean/land sites",list(p.PAIR_POINTS))
    if clim:
        d=a.climatology(s.to_dict("records"),r.to_dict("records"),site)
        st.caption("2023–2025 sample-period seasonal means (three years at most per calendar month), not a 30-year climate normal.")
        fig,ax=plt.subplots(2,1,figsize=(10,5.5),sharex=True,layout="constrained");ax[0].plot(d.index,d.mean_sst,"o-",color="#cf6c37");ax[0].set_ylabel("SST °C");ax[1].bar(d.index,d.mean_rain,color="#197a9e");ax[1].set(ylabel="Monthly rain (mm)",xlabel="Calendar month",xticks=range(1,13));draw(fig);st.dataframe(d)
    else:
        lag=st.slider("Lag months (positive: SST leads rain)",-6,6,0);anom=st.checkbox("Remove matched calendar-month means")
        d,c=a.match_months(s.to_dict("records"),r.to_dict("records"),site,lag,anom)
        st.metric("Pearson r (descriptive)","Unavailable" if c is None else f"{c:+.3f}");st.caption(f"{len(d)} exact matched month pairs; association not causation or prediction. Short 2023–2025 period; seasonal dependence and autocorrelation remain.")
        fig,ax=plt.subplots(figsize=(6.6,4.2),layout="constrained");ax.scatter(d.x,d.y,c="#137c92");ax.set(xlabel="SST"+(" anomaly" if anom else "")+" (°C)",ylabel="Rain"+(" anomaly" if anom else "")+" (mm)");draw(fig);st.dataframe(d[["month","sst_C","rain_mm","x","y"]],hide_index=True)
        st.caption("The two samples are offshore ERSST and separate coastal ERA5 grid locations, not basin averages.")
def cyclone():
    d,obj=get("fengal_sst");track=pd.read_csv(p.DATA/"archive/fengal_track.csv")
    st.info("Retrospective only: FENGAL (2024) official archive track and same-day NOAA OISST nearest valid native cells. No intensity or landfall forecast.")
    fig,ax=base_map((77,91,3,16),"FENGAL sampled track and SST analysis points");ax.plot(track.LON,track.LAT,".-",color="#bb5638",lw=1,label="IBTrACS main track");sc=ax.scatter(d.lon,d.lat,c=d.sst_C,s=105,cmap="turbo",edgecolors="black",label="Matched SST",zorder=3);fig.colorbar(sc,ax=ax,label="°C");ax.legend();draw(fig)
    st.dataframe(d,hide_index=True);st.caption("Match nearest track sample within 6 hours of daily field midpoint, then nearest valid ocean center within 75 km. Over-land and unmatched cases omitted; SST does not establish cyclone causation or intensification.")
    download("fengal_sst_context.kmz",e.build("FENGAL retrospective SST",obj["kind"]+"; "+str(obj["source"]),d.to_dict("records"),"sst_C","°C"))
def dashboard():
    st.write("Published atmospheric/ocean indices, forecast model sample fields, and historical pairs.")
    if st.button("Refresh six public provider snapshots",type="primary"):
        with st.spinner("Fetching independent public model and index feeds; this can take several minutes."):
            status=p.refresh();cached.clear()
        st.json(status)
    rows=[]
    for name in p.NAMES:
        try:
            obj,where=cached(name);d=pd.DataFrame(obj["rows"]);rows.append(dict(dataset=name,records=len(d),first=d.time.min(),last=d.time.max(),storage=where,retrieved=obj["retrieved_utc"]))
        except (OSError,ValueError) as ex:rows.append(dict(dataset=name,storage=str(ex)))
    st.dataframe(pd.DataFrame(rows),hide_index=True)
    st.markdown("**Scientific interpretation:** ENSO, IOD and MJO measure different modes of variability; do not combine them into a deterministic flood, rainfall or cyclone risk score.")
    for path in (p.DATA/"latest"/"refresh_status.json",p.DATA/"archive"/"refresh_status.json"):
        if path.exists():
            with st.expander(f"{path.parent.name} refresh report"):st.json(json.loads(path.read_text()))
    st.markdown("[NOAA CPC indices](https://www.cpc.ncep.noaa.gov/data/indices/) · [NOAA PSL DMI](https://psl.noaa.gov/data/timeseries/month/DMI/) · [Bureau of Meteorology MJO](https://www.bom.gov.au/climate/mjo/) · [NOAA OISST](https://www.ncei.noaa.gov/products/optimum-interpolation-sst) · [Argo data access](https://argo.ucsd.edu/data/)")    
def page(n):
    st.title(TITLES[n]);st.caption("COASTAL-V1.0F • Research and educational digital twin • CPU rendering, no WebGL required.")
    functions={437:lambda:index_page("nino","nino34_C","°C"),438:lambda:index_page("dmi","dmi_C","°C"),439:mjo,440:lambda:sst_page("Arabian Sea"),441:lambda:sst_page("Bay of Bengal"),442:profile_page,443:lambda:coupled_page(True),444:lambda:coupled_page(False),445:lambda:history_page(False),446:lambda:history_page(True),447:cyclone,448:dashboard}
    try:functions[n]()
    except (ValueError,KeyError,OSError) as ex:st.warning(f"Dataset/analysis unavailable: {ex}")

"""Streamlit pages for the shared coastal atlas and model/report analysis."""
from datetime import timedelta, date
from pathlib import Path
import json,hashlib,math
import pandas as pd
import streamlit as st
from . import coastline as c,providers as p,analysis as a,maps,kml

TITLES={
370:"Global coastline atlas",371:"Coastal distance and region explorer",
372:"Coastal rainfall forecast",373:"Coastal precipitation accumulation",
374:"Coastal weather dashboard",375:"Coastal wind and pressure",
376:"Cloud, temperature and humidity",377:"Marine waves and swell",
378:"Sea surface temperature and ocean currents",379:"Coastal river discharge",
380:"Rainfall and river discharge comparison",381:"Reported tropical cyclones and floods",
382:"Historical cyclone track explorer",383:"Cyclone track–coast proximity",
384:"Integrated coastal observatory",385:"Coastal soil moisture and evapotranspiration",
386:"Global coastal weather sample map",387:"Historical rainfall and monsoon context"
}
NOTE="Research visualization: modeled forecasts and reported alerts, not official warnings, measured local conditions, inundation, flood depth, landing/landfall prediction, emergency advice or marine navigation."
@st.cache_data(ttl=900,show_spinner=False)
def series(kind,points,variables,days=3,past=0,start=None,end=None):
    return p.get_series(kind,points,variables,days,past,start,end)
@st.cache_data(ttl=900,show_spinner=False)
def alerts():return p.get_gdacs()

def state():return st.session_state.setdefault("coastal_v10a",{})
def coordinate(key,marine=False):
    options=c.MARINE_SITES if marine else c.SITES
    name=st.selectbox("Reference location",list(options)+["Custom WGS84 coordinates"],key=key+"site")
    if name in options:
        y,x=options[name];st.caption(f"{y:.3f}° latitude · {x:.3f}° longitude (approximate reference point)")
    else:
        y=st.number_input("Latitude (°)",-90.,90.,12.91,step=.01,format="%.4f",key=key+"lat")
        x=st.number_input("Longitude (°)",-180.,180.,74.85,step=.01,format="%.4f",key=key+"lon")
    return name,y,x
def mapview(markers=(),tracks=(),extent=(-180,180,-85,85),title="Coastal atlas",unit="",scale=110,rivers=False):
    html=maps.render(markers,tracks,extent,title,unit,scale=scale,rivers=rivers)
    if hasattr(st,"iframe"):st.iframe(html,height=585)
    else:st.components.v1.html(html,height=585,scrolling=True)
def export(data,filename,label="Download source values and provenance"):
    st.download_button(label,json.dumps(data,indent=2,allow_nan=False).encode(),filename,"application/json",key=filename)
def ge(points=(),tracks=(),name="coastal",title="Global coastal context",scale=110,rivers=False):
    st.download_button("Download Google Earth KMZ",kml.kmz(points,tracks,title=title,scale=scale,rivers=rivers),name+".kmz","application/vnd.google-earth.kmz",key="ge_"+name)
def resolution(key):
    return st.selectbox("Coastline resolution (generalized)",[110,50],format_func=lambda v:f"1:{v} million",key=key+"resolution")
def fail(ex):
    st.error(f"Provider or input unavailable ({type(ex).__name__}). No replacement values were generated.")
    # Error message from known validators is safe/short; avoid echoing arbitrary network errors.
    if isinstance(ex,ValueError):st.caption(str(ex)[:200])

def request(key,signature,fn,auto=False):
    """Clear stale results on query change or failed fetch, never show unrelated data."""
    d=state()
    if st.button("Fetch / refresh provider data",key=key+"fetch") or auto:
        try:
            with st.spinner("Retrieving model / catalogue data…"):
                d[key]=(signature,fn())
        except Exception as ex:
            d.pop(key,None);fail(ex)
    previous=d.get(key)
    if previous and previous[0]==signature:return previous[1]
    st.info("Select a location and fetch provider data. Successful responses are cached for up to 15 minutes.")
    return None
def source(s):
    st.caption(f"{s['source']} | {s['model']} | retrieved {s['retrieved']} UTC | requested {s['requested']} | model grid {s['grid']} | valid time UTC. Retrieval time is not an initialization timestamp.")
    if all(v is None for arr in s["series"].values() for v in arr):st.warning("All returned values are missing; select another valid model grid location.")
def frame(s):
    return pd.DataFrame({"time_utc":pd.to_datetime(s["times"],utc=True),**s["series"]})
def chart(s,keys,bar=False):
    df=frame(s)
    for v in keys:
        st.markdown("**"+v.replace("_"," ").capitalize()+" ("+s["units"][v]+")**")
        if df[v].notna().any():
            (st.bar_chart if bar else st.line_chart)(df,x="time_utc",y=v)
        else:st.info("No available values for this variable.")
def one(kind,variables,key,marine=False,bar=False,mode="standard"):
    name,y,x=coordinate(key,marine)
    if kind=="river":st.info("Choose a coordinate on the intended river. The modeled grid may select a different river; verify against the GloFAS map and an official gauge.")
    if kind=="marine":st.info("Choose an offshore water point. The model grid is not suitable for coastal navigation.")
    if "wind_direction_10m" in variables:st.caption("Meteorological wind direction is where the wind comes from (degrees clockwise from north).")
    if "ocean_current_direction" in variables:st.caption("Ocean current direction indicates where the current is heading (degrees clockwise from north).")
    days=st.slider("Forecast days",1,7,3,key=key+"days")
    past=st.slider("Previous model days",0,7,0,key=key+"past") if kind=="weather" else 0
    s=request(key,(kind,y,x,tuple(variables),days,past),lambda:series(kind,((y,x),),tuple(variables),days,past)[0])
    if s is None:
        mapview([maps.marker(y,x,name,"Requested coordinate")],extent=maps.local_extent(y,x),title="Selected coastal point",scale=50 if kind=="river" else 110,rivers=kind=="river");return
    source(s);idx=st.slider("Valid time index",0,len(s["times"])-1,0,key=key+"time") if len(s["times"])>1 else 0
    v=variables[0];val=s["series"][v][idx]
    mapview([maps.marker(y,x,name,"Requested coordinate"),maps.marker(*s["grid"],"Model grid",f"{v}: {val} {s['units'][v]} · {s['times'][idx]}",val)],extent=maps.local_extent(y,x),title="Coastline and model grid",unit=s["units"][v],scale=50 if kind=="river" else 110,rivers=kind=="river")
    st.caption("Selected valid timestamp: "+s["times"][idx])
    cols=st.columns(min(len(variables),3))
    for i,v in enumerate(variables):
        val=s["series"][v][idx];cols[i%len(cols)].metric(v.replace("_"," "),f"{val:.2f} {s['units'][v]}" if val is not None else "Missing")
    if mode=="accum":
        cumulative=a.accumulation(s,"precipitation")
        if cumulative[-1] is None:st.warning("An incomplete interval or missing value interrupts the cumulative total.")
        st.line_chart(pd.DataFrame({"utc":pd.to_datetime(s["times"],utc=True),"cumulative_mm":cumulative}),x="utc",y="cumulative_mm")
        st.dataframe([{"UTC calendar day":d,"complete day precipitation (mm)":v} for d,v in a.daily_precip(s).items()],hide_index=True)
        st.caption("Hourly values are preceding-hour increments. The running accumulation starts at the first supplied interval (possibly before midnight). Incomplete calendar days are null.")
    chart(s,variables,bar=bar)
    st.dataframe(frame(s),hide_index=True);export(s,key+".json")
    chosen=st.selectbox("Variable for timestamped Google Earth layer",variables,key=key+"kml")
    ge(kml.series_points(s,chosen),name=key,title=s["source"]+" · "+chosen,scale=50 if kind=="river" else 110,rivers=kind=="river")
def atlas():
    st.write("Explore the global coastline and select approximate coastal city coordinates. The dataset contains generalized shoreline lines, not country/administrative polygons.")
    region=st.selectbox("Map extent",["World","Indian Ocean and South Asia","India","Karnataka coast"])
    extents={"World":(-180,180,-85,85),"Indian Ocean and South Asia":(30,120,-40,40),"India":(67,98,5,38),"Karnataka coast":(72.5,77.5,11,16)}
    markers=[maps.marker(y,x,n,"Approximate city reference") for n,(y,x) in c.SITES.items()]
    scale=resolution("atlas");show_rivers=st.checkbox("Show major rivers and lake centerlines",value=True)
    mapview(markers,extent=extents[region],scale=scale,rivers=show_rivers)
    st.metric("Mapped coastline lines",len(c.lines(scale)));st.metric("Coastline segments",len(c.segments(scale)))
    f=c.COAST_DATASETS[scale]
    st.download_button("Download selected coastline GeoJSON",f.read_bytes(),f.name,"application/geo+json")
    st.download_button("Download major river/lake centerlines GeoJSON",c.RIVER_DATA.read_bytes(),c.RIVER_DATA.name,"application/geo+json")
    st.download_button("Download generalized land polygons GeoJSON",c.LAND_DATA.read_bytes(),c.LAND_DATA.name,"application/geo+json")
    ge(markers,name="global_coastline",scale=scale,rivers=show_rivers);st.link_button("Natural Earth source", "https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-coastline/")
def distance():
    n,y,x=coordinate("distance")
    scale=resolution("distance");d=c.distance_km(y,x,scale);st.metric("Approximate distance to mapped shoreline",f"{d:.2f} km")
    st.caption("Minimum great-circle arc distance to the selected Natural Earth coastline line segments. Unsigned; no land/water classification or local surveying accuracy.")
    mapview([maps.marker(y,x,n,f"Mapped-coast distance {d:.2f} km",d)],extent=maps.local_extent(y,x),unit="km",scale=scale)
    ge([maps.marker(y,x,n,f"Generalized shoreline distance {d:.2f} km")],name="coast_distance",scale=scale)
def compare():
    n,y,x=coordinate("compare");st.info("The weather point and selected GloFAS grid may represent different areas. Same-day comparison is descriptive, not a runoff or flood forecast.")
    days=st.slider("Forecast days",2,7,5,key="cmpdays")
    res=request("comparison",(y,x,days),lambda:(series("weather",((y,x),),("precipitation",),days,1)[0],series("river",((y,x),),("river_discharge",),days,1)[0]))
    if not res:return
    rain,river=res;source(rain);source(river)
    rows=a.compare(rain,river)
    if rows:
        df=pd.DataFrame(rows);st.dataframe(df,hide_index=True)
        st.bar_chart(df,x="date",y="precipitation_mm");st.line_chart(df,x="date",y="river_discharge")
        st.caption("Precipitation mm per complete UTC calendar day; modeled daily discharge in "+river["units"]["river_discharge"]+". Null means missing or incomplete.")
    else:st.warning("No aligned daily values.")
    mapview([maps.marker(*rain["grid"],"Weather grid"),maps.marker(*river["grid"],"River grid")],extent=maps.local_extent(y,x),scale=50,rivers=True)
    export({"weather":rain,"river":river,"aligned":rows},"rain_discharge.json")
    ge(kml.series_points(rain,"precipitation")+kml.series_points(river,"river_discharge"),name="rain_discharge",scale=50,rivers=True)
def gdacs():
    st.caption("GDACS event points are situational-awareness reports, not storm positions, official local warnings, forecast tracks or inundation footprints.")
    st.link_button("Official India cyclone bulletins (IMD/RSMC)", "https://rsmcnewdelhi.imd.gov.in/")
    st.link_button("GDACS event site", "https://www.gdacs.org/")
    r=request("gdacs",("gdacs",),alerts)
    if r is None:return
    st.caption(r["source"]+" · retrieved "+r["retrieved"])
    typ=st.multiselect("Event types",["TC","FL"],default=["TC","FL"],format_func=lambda x:{"TC":"Tropical cyclone","FL":"Flood"}[x])
    rows=[e for e in r["events"] if e["event_type"] in typ]
    ms=[maps.marker(e["lat"],e["lon"],e["title"],f"{e['event_type']} | provider level {e['alert']} | published {e['published']}") for e in rows]
    mapview(ms,title="Reported GDACS events");st.dataframe(rows,hide_index=True)
    if not rows:st.info("No matching geolocated RSS entries in the retrieved feed. This is not evidence of no hazards.")
    export(r,"gdacs_events.json");ge(ms,name="gdacs_event_points")
def upload_track(key):
    st.link_button("NOAA IBTrACS data archive","https://www.ncei.noaa.gov/products/international-best-track-archive")
    st.caption("Use a basin/storm subset of the NOAA CSV archive. Historical best tracks may be revised. Wind averaging periods can differ by agency; no derived Saffir–Simpson category.")
    st.download_button("Download CSV header template",(c.DATA.parent/"ibtracs_template.csv").read_bytes(),"ibtracs_template.csv","text/csv",key=key+"template")
    f=st.file_uploader("IBTrACS CSV subset (≤15 MB)",type=["csv"],key=key+"file")
    if f is None:return
    try:
        blob=f.getvalue();rows,skipped=a.track_csv(blob)
        if not rows:st.warning("No valid storm samples.");return None
        ids={r["sid"]:r["name"] for r in rows}
        sid=st.selectbox("Storm SID",sorted(ids),format_func=lambda x:x+" — "+ids[x],key=key+"sid")
        rows=[r for r in rows if r["sid"]==sid]
        st.caption(f"Operator uploaded CSV · SHA256 {hashlib.sha256(blob).hexdigest()} · skipped rows in file {skipped} · source authenticity not independently verified.")
        return rows
    except Exception as ex:fail(ex)
def tracks(prox=False):
    rows=upload_track("prox" if prox else "track")
    if not rows:return
    scale=resolution("track")
    if len(rows)>500:
        st.warning("Choose a smaller storm subset (≤500 samples).");return
    if prox:
        rows=a.proximity(rows,scale)
        st.metric("Minimum sampled distance to generalized coastline",f"{min(r['distance_km'] for r in rows):.2f} km")
        st.caption("Distance is sampled at track timestamps, unsigned, and is not a landfall time or land/water crossing. Small islands and local geometry may be omitted.")
        st.line_chart(pd.DataFrame(rows),x="time",y="distance_km")
    else:
        st.caption("Wind values in knots, agency-specific averaging periods. Compare within one source only.")
        st.line_chart(pd.DataFrame(rows),x="time",y="usa_wind_kt");st.line_chart(pd.DataFrame(rows),x="time",y="wmo_wind_kt")
    mk=[maps.marker(r["lat"],r["lon"],r["name"]+" · "+r["time"],str({k:v for k,v in r.items() if k not in ("lat","lon")}),r.get("distance_km")) for r in rows]
    line=[[r["lon"],r["lat"]] for r in rows]
    mapview(mk,[line],title="Historical best track",unit="km" if prox else "",scale=scale)
    st.dataframe(rows,hide_index=True);export(rows,"coast_proximity.json" if prox else "historical_tracks.json")
    ge([dict(m,time=r["time"]) for m,r in zip(mk,rows)],[line],name="cyclone_coast" if prox else "cyclone_track",scale=scale)
def integrated():
    st.write("Compare separate forecast grids and reported events; no combined hazard index is calculated.")
    n,y,x=coordinate("int")
    st.caption("For the marine sample choose a separate offshore point. For GloFAS select a valid river location in its dedicated page.")
    my=st.number_input("Offshore latitude",-90.,90.,12.91,step=.01,key="intmlat")
    mx=st.number_input("Offshore longitude",-180.,180.,74.4,step=.01,key="intmlon")
    run=st.checkbox("Auto refresh every 15 minutes while this page is active",key="coast_auto")
    @st.fragment(run_every="15m" if run else None)
    def panel():
        signature=(y,x,my,mx)
        def pull():
            # Each independent provider has independent status; no fabricated fallback.
            ret={}
            calls={"weather":lambda:series("weather",((y,x),),("precipitation","temperature_2m","wind_speed_10m","pressure_msl"),3,0)[0],
                   "marine":lambda:series("marine",((my,mx),),("wave_height","wave_period"),3,0)[0],
                   "river":lambda:series("river",((y,x),),("river_discharge",),3,0)[0],
                   "gdacs":alerts}
            for kind,fn in calls.items():
                try:ret[kind]={"data":fn(),"status":"Retrieved"}
                except Exception as ex:ret[kind]={"status":"Unavailable: "+type(ex).__name__}
            return ret
        r=request("integrated",signature,pull,auto=run)
        if r is None:return
        st.dataframe([{"provider":key,"status":obj["status"],"retrieved":obj.get("data",{}).get("retrieved")} for key,obj in r.items()],hide_index=True)
        ms=[maps.marker(y,x,n,"Weather / GloFAS request"),maps.marker(my,mx,"Marine request")]
        for kind,obj in r.items():
            if "data" not in obj:continue
            s=obj["data"]
            if kind!="gdacs":
                source(s)
                first=list(s["series"])[0]
                idx=a.nearest_hour(s,p.now().isoformat());val=s["series"][first][idx]
                st.write(f"{first}: {val} {s['units'][first]} · valid {s['times'][idx]}")
                ms.append(maps.marker(*s["grid"],kind+" grid",f"{first} {val} {s['units'][first]}"))
                chart(s,[first])
        # Keep only nearby reported events on the local map; all retrieved reports stay in export.
        gd=r.get("gdacs",{}).get("data",{})
        ms.extend(maps.marker(e["lat"],e["lon"],e["title"],"GDACS "+e["event_type"]+" · "+e["alert"]) for e in gd.get("events",[]) if c.haversine(y,x,e["lat"],e["lon"])<=1000)
        mapview(ms,extent=maps.local_extent(y,x,10),title="Coastal monitoring layers");export(r,"integrated_coastal.json");ge(ms,name="coastal_integrated")
    panel()
def soil():one("weather",("soil_moisture_0_to_1cm","et0_fao_evapotranspiration"),"soil")
def global_snapshot():
    names=st.multiselect("Approximate coastal reference points",list(c.SITES),default=list(c.SITES)[::3])
    v=st.selectbox("Model variable",["precipitation","temperature_2m","wind_speed_10m","pressure_msl","cloud_cover"])
    if not names:st.info("Select at least one location.");return
    if len(names)>20:st.warning("Select no more than 20 points per request.");return
    pts=tuple(c.SITES[n] for n in names)
    r=request("global",(tuple(names),v),lambda:series("weather",pts,(v,),2,0))
    if not r:return
    common=sorted(set.intersection(*(set(s["times"]) for s in r)))
    if not common:st.warning("No common valid times.");return
    t=st.select_slider("Shared UTC valid time",options=common)
    rows=[]
    for name,s in zip(names,r):
        val=s["series"][v][s["times"].index(t)]
        rows.append(dict(site=name,lat=s["grid"][0],lon=s["grid"][1],value=val,unit=s["units"][v],requested=s["requested"],retrieved=s["retrieved"],valid=t))
    units={q["unit"] for q in rows}
    if len(units)!=1:st.error("Inconsistent provider units; map blocked.");return
    ms=[maps.marker(q["lat"],q["lon"],q["site"],f"{v}: {q['value']} {q['unit']} · {t}",q["value"]) for q in rows]
    mapview(ms,title="Global sampled coastal forecasts",unit=rows[0]["unit"]);st.caption("Color scale spans available samples at this timestamp. No interpolation or worldwide gridded field.")
    st.dataframe(rows,hide_index=True);export({"variable":v,"source":p.SOURCE["weather"],"samples":rows},"coastal_samples.json");ge([dict(m,time=t) for m in ms],name="coastal_snapshot")
def historical():
    n,y,x=coordinate("archive")
    # Default previous complete calendar year; valid up to seven days before today.
    today=p.now().date();last=today.year-1
    start=st.date_input("Start (UTC)",date(last,1,1),max_value=today-timedelta(days=7))
    end=st.date_input("End (UTC)",min(date(last,12,31),today-timedelta(days=7)),max_value=today-timedelta(days=7))
    r=request("archive",(y,x,str(start),str(end)),lambda:series("archive",((y,x),),("precipitation_sum",),3,0,str(start),str(end))[0])
    if r is None:return
    source(r);rows=a.monthly(r)
    st.caption("ERA5 model reanalysis, not rain-gauge measurements; totals only for complete calendar months. Regional monsoon behavior needs multi-year climatology and spatial sampling.")
    st.bar_chart(pd.DataFrame(rows),x="month",y="total_mm");st.dataframe(rows,hide_index=True)
    chart(r,["precipitation_sum"],bar=True);mapview([maps.marker(*r["grid"],n,"ERA5 grid")],extent=maps.local_extent(y,x))
    export({"series":r,"monthly":rows},"historical_coastal_rain.json");ge(kml.series_points(r,"precipitation_sum"),name="coastal_archive")

PAGES={
370:atlas,371:distance,
372:lambda:one("weather",("precipitation","rain","showers","precipitation_probability"),"rain",bar=True),
373:lambda:one("weather",("precipitation",),"accum",bar=True,mode="accum"),
374:lambda:one("weather",("temperature_2m","relative_humidity_2m","precipitation","wind_speed_10m","pressure_msl"),"weather"),
375:lambda:one("weather",("wind_speed_10m","wind_gusts_10m","wind_direction_10m","pressure_msl"),"wind"),
376:lambda:one("weather",("cloud_cover","temperature_2m","relative_humidity_2m"),"cloud"),
377:lambda:one("marine",("wave_height","wave_period","wave_direction","swell_wave_height","swell_wave_period","swell_wave_direction"),"wave",marine=True),
378:lambda:one("marine",("sea_surface_temperature","ocean_current_velocity","ocean_current_direction"),"ocean",marine=True),
379:lambda:one("river",("river_discharge",),"river"),
380:compare,381:gdacs,382:lambda:tracks(False),383:lambda:tracks(True),384:integrated,385:soil,386:global_snapshot,387:historical
}
def page(num):
    st.title(TITLES[num]);st.caption(NOTE)
    st.caption("Open-Meteo public endpoints: non-commercial use; check provider terms for deployment. Attribution: Open-Meteo and underlying model providers. Natural Earth vector layers: public domain.")
    PAGES[num]()

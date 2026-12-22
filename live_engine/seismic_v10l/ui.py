"""Regional research views. Source classes kept separate."""
import json
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt
from .terrain import ROOT,FIXTURES,load_terrain
from .research import events,depth_rows,historic_waveform,descriptors,parse_gnss,relative_gnss,load_demo,conceptual_layers
from .graphics import base_lines,coast,relief,profile,history,depths,gnss

def show(fig):
    fig.tight_layout();st.pyplot(fig);plt.close(fig)
def terrain_source():
    lat,lon,z,meta=load_terrain()
    st.caption("NOAA NCEI ETOPO 2022 • model archive • 0.05° (~5–6 km) sampled grid • elevation positive up; bathymetry negative.")
    st.caption("Regional relief is not local fault geometry, a survey, or a hazard assessment.")
    return lat,lon,z,meta
def terrain_page():
    st.title("Western Ghats terrain")
    lat,lon,z,meta=terrain_source()
    a,b,c=st.columns(3);a.metric("Grid cells",f"{z.size:,}");b.metric("Lowest sample (m)",f"{z.min():,.0f}");c.metric("Highest sample (m)",f"{z.max():,.0f}")
    fig,ax=plt.subplots(figsize=(9,6));relief(ax,fig,lat,lon,z);show(fig)
    st.download_button("Download terrain KMZ", (ROOT/"google_earth/seismic_v10l/terrain_overlay.kmz").read_bytes(),"terrain_overlay.kmz")
    st.link_button("NOAA ETOPO source",meta["citation"])
def transect_page():
    st.title("Western Ghats terrain transect")
    lat,lon,z,_=terrain_source()
    y=st.slider("Requested latitude (°N)",float(lat[0]),float(lat[-1]),float(lat[np.argmin(abs(lat-13))]),step=.05,format="%.3f")
    fig,(a,b)=plt.subplots(2,1,figsize=(9,8))
    relief(a,fig,lat,lon,z,False);actual=profile(b,lat,lon,z,y);a.axhline(actual,c="#9b293b",lw=1.6)
    show(fig);st.caption(f"Nearest sampled latitude: {actual:.5f}°N. No interpolation or subsurface inference.")
def craton_page():
    st.title("Dharwar Craton geological context")
    st.info("Educational regional geology. No georeferenced local lithology polygons, fault traces or measured crust thickness are supplied.")
    st.write("The Dharwar Craton contains ancient continental crust, including gneiss and greenstone assemblages. The Western Ghats form a regional mountain chain along western India; terrain alone cannot identify rock type or fault activity.")
    st.table([{"Geological category":a,"Interpretation":b} for a,b in [("Gneiss and granitoid","Ancient continental crustal material"),("Greenstone assemblages","Metamorphosed volcanic and sedimentary rock assemblages"),("Granulite","High-grade metamorphic rock; not a mapped location here")]])
    st.markdown("[Geological Society of India](https://www.geosocindia.org/) · [Geological Survey of India](https://www.gsi.gov.in/) · [UNESCO Western Ghats](https://whc.unesco.org/en/list/1342/)")
    thickness=st.slider("Illustrative crust thickness (km)",20,60,35)
    fig,ax=plt.subplots(figsize=(8,4))
    for (name,top,bottom),color in zip(conceptual_layers(thickness),["#c4a37d","#97765d","#52686d"]):
        ax.barh((top+bottom)/2,1,height=bottom-top,color=color);ax.text(0,(top+bottom)/2,name,va="center",ha="center",color="white" if top else "#292721",fontsize=10)
    ax.set(ylim=(80,0),xlim=(-.5,.5),xticks=[],ylabel="Illustrative depth (km)",title="Conceptual section — not a regional measurement");show(fig)
def plates_page():
    st.title("Regional plate-boundary context")
    st.caption("PB2002 global plate-boundary model; Natural Earth coastlines. Not a local fault map.")
    fig,ax=plt.subplots(figsize=(10,6));coast(ax)
    base_lines(ax,"data/seismic/assets/PB2002_boundaries.geojson",color="#b85d38",lw=.9)
    ax.scatter(75.55,12.926,marker="*",s=100,c="#204a85",label="User-reported bulletin location (unverified)")
    ax.set(xlim=(50,110),ylim=(-10,40),xlabel="Longitude (°E)",ylabel="Latitude (°N)",title="South Asia • broad tectonic context");ax.legend(loc="lower left");ax.grid(alpha=.2);show(fig)
    st.markdown("[PB2002 model paper](https://doi.org/10.1029/2001GC000252). Karnataka lies in the Indian plate interior. Regional lines cannot establish the source of an individual event.")
def catalog_source():
    meta,rows=events();st.caption("Bundled USGS earthquake catalogue query • 2015-01-01 to 2025-12-31 00:00 UTC • 8–19°N, 72–81°E.")
    st.caption("Catalogue completeness varies. No prediction or inference from missing events.")
    return meta,depth_rows(rows)
def historical_page():
    st.title("Regional historical earthquake distribution")
    meta,rows=catalog_source()
    threshold=st.slider("Minimum reported magnitude",0.,6.,0.,.1)
    rows=[r for r in rows if r["mag"]>=threshold]
    st.metric("Selected reported events",len(rows))
    fig,ax=plt.subplots(figsize=(8,6));history(ax,fig,rows);show(fig)
    st.dataframe(rows)
    st.link_button("Original USGS query",meta["source_url"])
def depth_page():
    st.title("Reported crustal event depths")
    _,rows=catalog_source()
    fig,ax=plt.subplots(figsize=(9,4));depths(ax,rows);show(fig)
    st.dataframe([{"event_id":r["id"],"reported_depth_km":r["depth_km"],"magnitude":r["mag"],"type":r["mag_type"],"notes":r["depth_note"]} for r in rows])
    st.warning("Depths are catalogue estimates, not a crust thickness model or a waveform-derived depth fit. No local source classification is made.")
def waveform_page():
    st.title("Historical waveform review")
    st.info("Archived ANMO waveform from 1 Jan 2025, outside Karnataka. It is not a waveform of the user-reported Dakshina Kannada event.")
    t=historic_waveform();a=np.asarray(t.data,dtype=float);fs=float(t.stats.sampling_rate)
    st.write(f"{t.id} • {t.stats.starttime} • {fs:g} Hz • raw amplitude (calibration not established)")
    fig,ax=plt.subplots(figsize=(10,4));ax.plot(np.arange(len(a))/fs,a,lw=.7,c="#286c93");ax.set(xlabel="Seconds from record start",ylabel="Raw sample units",title="Archived waveform");show(fig)
    st.json(descriptors(a));st.caption("Raw descriptors are not calibrated PGA, PGV or Richter magnitude.")
def gnss_page():
    st.title("Regional GNSS displacement review")
    st.warning("Synthetic demonstration by default; no measured Karnataka GNSS stations are bundled. Changes are relative to the first epoch, not strain or a validated crustal velocity.")
    mode=st.radio("Data source",["Synthetic example","Authorized ENU CSV"],horizontal=True)
    if mode=="Synthetic example":rows=load_demo()
    else:
        st.code("time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00Z,0,0,0\n2025-01-02T00:00:00Z,1,2,0",language="csv")
        st.text_input("Reference frame / station metadata (research notes)")
        f=st.file_uploader("Upload authorized ENU CSV",type="csv")
        if f is None:return
        try:rows=parse_gnss(f.getvalue())
        except ValueError as exc:st.error(str(exc));return
        st.caption("User-supplied data; station/reference-frame accuracy not independently verified.")
    d=relative_gnss(rows);fig,ax=plt.subplots(figsize=(9,4));gnss(ax,d);show(fig);st.dataframe(d)
    st.markdown("[EarthScope GNSS data and reference frames](https://www.earthscope.org/)")
def provenance_page():
    st.title("Geological data provenance")
    _,_,_,m=terrain_source();st.json(m)
    meta,rows=events();st.write("Historical catalogue: "+str(len(rows))+" records");st.json(meta)
    st.table([{"Dataset":a,"Classification":b} for a,b in [("ETOPO 2022","Provider terrain model archive"),("USGS regional catalogue","Provider reported earthquakes"),("PB2002","Published broad tectonic model"),("ANMO waveform","Historical provider waveform, not Karnataka"),("Dharwar schematic","Conceptual educational model"),("ENU CSV","Synthetic demonstration"),("Dakshina Kannada report","User supplied; not independently confirmed")]])
    st.caption("SHA-256 checks local byte integrity, not independent provider authentication.")
def integrated_page():
    st.title("Integrated regional geological digital twin")
    lat,lon,z,_=terrain_source();_,rows=catalog_source()
    a,b,c=st.columns(3);a.metric("Terrain grid cells",f"{z.size:,}");b.metric("Archive earthquakes",len(rows));c.metric("Measured local GNSS","Not acquired")
    fig,(a,b)=plt.subplots(1,2,figsize=(12,5));relief(a,fig,lat,lon,z);history(b,fig,rows);show(fig)
    st.warning("No measured local crust model, event waveform or independently verified event classification. Not a warning system.")
    st.write("For live catalogue status and authorized data intake, open the V1.0K observatory pages. Terrain is a static archive, not a live satellite stream.")

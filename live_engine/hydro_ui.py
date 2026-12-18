"""Hydrology pages with separate model/observation/demo sources."""
from pathlib import Path
import os
import numpy as np
import streamlit as st
from .hydro_catalog import FIELDS,SOURCES
from ._core.store import manifest,read_field
from ._core.remote import read_manifest,read_remote_field
from ._core.plot import display_map
from ._core.render import kmz_bytes
from .grid_interpolator import sample
from .page_ui import embed
from . import hydro_basin as B
ROOT=Path(__file__).resolve().parents[1]
LOCAL="Archived NOAA model"
LATEST="Local provider model"
OBS="Local provider observations"
DEMO="Synthetic hydrology regression demo"
REMOTE_MODEL="Hosted model archive"
REMOTE_OBS="Hosted observation archive"
OPTIONS=[LOCAL,LATEST,OBS,REMOTE_MODEL,REMOTE_OBS,DEMO]
def config(k):
    val=os.environ.get(k,"")
    if not val:
        try:val=st.secrets.get(k,"")
        except (FileNotFoundError,KeyError):pass
    return val
def source(mode):
    if mode in (REMOTE_MODEL,REMOTE_OBS):
        kind="model" if mode==REMOTE_MODEL else "observation"
        url=config("HYDRO_MODEL_MANIFEST_URL" if kind=="model" else "HYDRO_OBSERVATION_MANIFEST_URL")
        if not url:return None,None,False
        m=read_manifest(url,allowed_kinds=(kind,));return url,m,True
    dp={LOCAL:"data/hydro/archived_noaa",LATEST:"data/hydro/latest_model",OBS:"data/hydro/latest_observation",DEMO:"data/demo/hydro"}[mode]
    root=ROOT/dp
    m=manifest(root)
    expected="synthetic" if mode==DEMO else "observation" if mode==OBS else "model"
    if m["layers"] and m.get("kind")!=expected:raise ValueError("Archive kind mismatch")
    return root,m,False
def page(title,field=None):
    st.title(title)
    mode=st.radio("Data source",OPTIONS,horizontal=True)
    if mode==DEMO:st.warning("SYNTHETIC — mathematical regression demonstration, not real weather or flood observations.")
    elif mode==LOCAL:st.info("Archived NOAA model output from 14 December 2026. Not current conditions.")
    try:
        root,m,remote=source(mode)
        if root is None:st.info("Configure the optional hosted hydrology manifest URL.");return
        opts=[k for k in FIELDS if k in m["layers"]]
        if not field and not opts:st.info("No validated hydrology data in this archive.");return
        k=field or st.selectbox("Scientific layer",opts,format_func=lambda x:FIELDS[x].label)
        st.caption(FIELDS[k].note)
        if k not in m["layers"]:
            providers=[name for sid,(name,_,kind,mapping) in SOURCES.items() if k in mapping]
            st.info("No validated data for this layer in selected archive. Import provider files or choose the explicitly synthetic demo.")
            if providers:st.write("Supported provider contracts: "+", ".join(providers))
            if k=="hydro_drought_z":st.write("Derive from complete monthly precipitation totals and 30 or more baseline years.")
            return
        s=read_remote_field(root,k,m) if remote else read_field(root,k,m)
        expected=m["kind"]
        if s.meta["kind"]!=expected:raise ValueError("Manifest and field kind disagree")
        st.caption(f"{s.meta['kind'].upper()} | {s.meta['source']} | {s.meta['provider_product_id']} | {s.meta['time_semantics']}")
        st.write(f"UTC period: {s.meta['period_start']} → {s.meta['period_end']}")
        st.caption(s.meta["provenance_note"])
        finite=s.values[np.isfinite(s.values)]
        a,b,c=st.columns(3);a.metric("Finite cells",f"{len(finite):,}");b.metric("Display minimum",f"{finite.min():.3g} {s.meta['units']}");c.metric("Display maximum",f"{finite.max():.3g} {s.meta['units']}")
        view=st.radio("View",["Global map","Canvas globe"],horizontal=True)
        if view=="Canvas globe":embed({k:s},k)
        else:st.plotly_chart(display_map(s),use_container_width=True)
        with st.expander("Sample nearest display cell"):
            lat=st.number_input("Latitude",min_value=-90.,max_value=90.,value=0.)
            lon=st.number_input("Longitude",min_value=-180.,max_value=180.,value=0.)
            value=float(sample(s,lon,lat,method="nearest"))
            st.write(f"{value:.4g} {s.meta['units']}" if np.isfinite(value) else "Unavailable / masked")
        st.download_button("Download Google Earth KMZ",kmz_bytes(s),("demo_" if expected=="synthetic" else "")+k+".kmz")
        with st.expander("Provenance and processing metadata"):st.json(s.meta)
        st.caption("Scientific visualization only; not official flood, drought, water-supply or evacuation guidance.")
    except Exception as e:st.error(f"Hydrology layer unavailable: {e}")
def basin_page():
    st.title("River basin boundary explorer")
    mode=st.radio("Basin source",["Imported boundaries","Synthetic geometry demonstration"])
    demo=mode.startswith("Synthetic");root=ROOT/("data/demo/hydro" if demo else "data/hydro/basins")
    if demo:st.warning("SYNTHETIC — arbitrary geometry, not real watersheds.")
    if not (root/"basins.json").exists():st.info("Import an authorized HydroBASINS WGS84 GeoJSON first.");return
    try:
        b=B.load(root)
        if b["kind"]!=("synthetic" if demo else "model"):raise ValueError("Basin kind mismatch")
        st.metric("Basin polygons / features",len(b["geojson"]["features"]));st.caption(b["processing"])
        st.plotly_chart(B.figure(b),use_container_width=True);st.download_button("Download basin boundaries KML",B.kml(b),"demo_basins.kml" if demo else "basins.kml")
    except Exception as e:st.error(f"Basin geometry unavailable: {e}")
def status():
    st.title("Hydrological provider and archive status")
    st.caption("Archive inventory (manifest entries, not a live provider connection or a full checksum audit).")
    rows=[];archives=[]
    for mode in (LOCAL,LATEST,OBS,DEMO):
        try:
            _,m,_=source(mode)
            entries=m.get("layers",{})
            count=0
            for k in FIELDS:
                if item:=entries.get(k):
                    meta=item["meta"]
                    if meta["kind"]!=m.get("kind"):raise ValueError("Archive and field kind disagree")
                    rows.append({"Layer":k,"Archive":mode,"Kind":meta["kind"],"Source":meta["source"],"End UTC":meta["period_end"]})
                    count+=1
            archives.append({"Archive":mode,"Hydrology layer entries":count,"Status":"Manifest entries present" if count else "No published hydrology entries"})
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            # Discard incomplete information from this archive, preserving other sources.
            rows=[r for r in rows if r["Archive"]!=mode]
            archives.append({"Archive":mode,"Hydrology layer entries":None,"Status":"Invalid/unreadable manifest"})
            st.warning(f"{mode}: archive manifest could not be read ({type(exc).__name__}).")
    st.dataframe(archives,hide_index=True,use_container_width=True)
    if rows:st.dataframe(rows,hide_index=True,use_container_width=True)
    else:st.info("No published hydrology layers yet. Install the optional archived or synthetic data package, or acquire authorized provider data.")
    st.write("Provider contracts (availability requires actual acquisition/import):")
    st.dataframe([{"Source":sid,"Class":kind,"Product":label,"Layer(s)":", ".join(mapping)} for sid,(label,url,kind,mapping) in SOURCES.items()],hide_index=True,use_container_width=True)
    st.caption("Data classes and source times differ by layer. Do not treat the archive as simultaneous or as a hazard warning.")

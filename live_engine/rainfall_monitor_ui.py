"""CPU-friendly rain map, forecast playback and distinct satellite import archive."""
from pathlib import Path
import os
import numpy as np
import streamlit as st
from . import rainfall_monitor as R,imerg_rainfall as I
from ._core.plot import display_map
from ._core.render import kmz_bytes
from .timeline_archive import read_index,load_series,gaps
from .timeline_remote import read_remote_index,load_remote_frame
from .timeline_exporter import kmz as timeline_kmz
from .timeline_ui import html_view

def config(key):
    if os.environ.get(key):return os.environ[key]
    try:return st.secrets.get(key,"")
    except (FileNotFoundError,KeyError):return ""

@st.cache_data(ttl=300,max_entries=8,show_spinner=False)
def field(root,key,remote):return R.load_noaa(root,key,remote)

@st.cache_data(ttl=300,max_entries=4,show_spinner=False)
def timeline(root,remote):
    if remote:
        idx=read_remote_index(root)
        if idx["kind"]!="model" or idx["mode"]!="forecast" or "rainfall" not in idx["fields"]:raise ValueError("Hosted index has no NOAA rainfall forecast")
        frames=[load_remote_frame(root,idx,i) for i in range(len(idx["frames"]))]
    else:idx,frames=load_series(root)
    if idx["kind"]!="model" or idx["mode"]!="forecast":raise ValueError("Expected forecast model archive")
    for f in frames:R.validate_noaa(f["rainfall"],"rainfall")
    return idx,frames

def chart(s,title,data):
    st.subheader(title)
    st.caption(f"{s.meta['source']} | {s.meta['product']} | Display grid {s.meta['grid_resolution_deg']}°")
    if "period_start" in s.meta:st.write(f"UTC interval: {s.meta['period_start']} — {s.meta['period_end']}")
    else:st.write(f"Run UTC: {s.meta['run_time']} | Valid UTC: {s.meta['valid_time']}")
    a=s.values[np.isfinite(s.values)]
    c1,c2,c3=st.columns(3);c1.metric("Valid grid coverage",f"{100*a.size/s.values.size:.1f}%")
    c2.metric("Grid maximum",f"{a.max():.2f} {s.meta['units']}");c3.metric("Grid cells with nonzero values",f"{100*np.count_nonzero(a)/a.size:.1f}%")
    st.caption("Grid-cell statistics, not land-area or population-weighted estimates. Missing grid cells are not zero. Colors saturate at the legend maximum.")
    st.plotly_chart(display_map(s),use_container_width=True)
    st.download_button("Download Google Earth Pro KMZ",data,file_name=f"{'imerg' if s.meta['kind']=='observation' else 'noaa'}_{s.field}.kmz",mime="application/vnd.google-earth.kmz")
    with st.expander("Scientific metadata"):st.json(s.meta)

def page():
    st.title("Global rainfall monitor")
    st.caption("Precipitation over land and ocean · NOAA model forecasts and separately imported NASA satellite-derived estimates")
    mode=st.radio("Rainfall data",["Historical NOAA example (14 Dec 2026)","Latest published NOAA rain rate","NOAA forecast playback","NOAA six-hour accumulation","NASA IMERG imported estimate"])
    if st.button("Reload data"):
        field.clear();timeline.clear()
    automatic=st.checkbox("Refresh published sources every five minutes while page is open",disabled=mode.startswith("Historical"))
    @st.fragment(run_every=300 if automatic and not mode.startswith("Historical") else None)
    def body():
        try:
            if mode.startswith("Historical"):
                st.info("Archived NOAA GFS model output, not current weather.")
                s=field(str(R.HIST),"rainfall",False);chart(s,"Instantaneous model precipitation rate",kmz_bytes(s))
            elif mode.startswith("Latest"):
                u=config("LIVE_MANIFEST_URL")
                if not u and (R.FORECAST/"index.json").exists():
                    idx,frames=timeline(str(R.FORECAST),False)
                    if idx["frames"][0]["run"]!=idx["frames"][0]["valid"]:raise ValueError("Latest archive does not include lead zero")
                    s=frames[0]["rainfall"]
                else:s=field(u or str(R.LATEST),"rainfall",bool(u))
                st.info("Most recently published model run. Check the valid UTC timestamp; this is not a live sensor.")
                chart(s,"Instantaneous model precipitation rate",kmz_bytes(s))
            elif mode.startswith("NOAA forecast"):
                u=config("RAINFALL_TIMELINE_INDEX_URL")
                local=[p.parent for p in sorted((R.ROOT/"data/timeline").glob("*/index.json")) if p.parent!=R.FORECAST]
                opts=[R.FORECAST]
                for p in local:
                    try:
                        idx=read_index(p)
                        if idx["kind"]=="model" and idx["mode"]=="forecast" and "rainfall" in idx["fields"]:opts.append(p)
                    except (OSError,ValueError,KeyError):pass
                src=st.selectbox("Forecast archive",([u] if u else [])+[str(p) for p in opts],format_func=lambda p:"Hosted rainfall timeline" if p==u else Path(p).name)
                idx,frames=timeline(src,src==u)
                st.info("Model forecast (not an observation). Playback uses only available validated frames.")
                st.caption(f"{len(frames)} frame(s) · Run UTC {idx['frames'][0]['run']} · Missing nominal slots {sum(g['missing'] for g in gaps(idx))}")
                if len(frames)>1:
                    view=st.radio("Forecast display",["Animated playback","Selected UTC map"],horizontal=True)
                    if view=="Animated playback":html_view(idx,frames,"rainfall")
                else:view="Selected UTC map"
                if view=="Selected UTC map":
                    i=st.selectbox("Valid UTC",range(len(frames)),format_func=lambda i:idx["frames"][i]["valid"])
                    s=frames[i]["rainfall"];chart(s,"Selected forecast rain rate",kmz_bytes(s))
                st.download_button("Download complete time-enabled forecast KMZ",timeline_kmz(idx,frames,"rainfall"),"noaa_rainfall_forecast.kmz",mime="application/vnd.google-earth.kmz")
                st.dataframe([{"Run UTC":r["run"],"Valid UTC":r["valid"]} for r in idx["frames"]],hide_index=True)
            elif mode.startswith("NOAA six"):
                u=config("RAINFALL_ACCUM_MANIFEST_URL")
                st.info("Direct six-hour APCP model total. No accumulation is inferred from instantaneous rate.")
                s=field(u or str(R.ACCUM),"hydro_total_precip",bool(u));chart(s,"Six-hour precipitation accumulation",kmz_bytes(s))
            else:
                st.info("NASA GPM IMERG Early V07B estimates, imported from authorized files. Not a model forecast or a ground radar image.")
                paths=sorted(R.IMERG.glob("*/imerg.npz"),reverse=True)
                if not paths:
                    st.warning("No imported IMERG archive. Download a full half-hour Early V07B granule and use the import-file command in the README.")
                    st.link_button("NASA Earthdata IMERG data",I.URL);return
                p=st.selectbox("Imported observation interval",paths,format_func=lambda p:p.parent.name)
                quantity=st.radio("Quantity",["30-minute mean rate (mm/h)","30-minute total (mm)"])
                s=I.load(p,quantity.startswith("30-minute total"))
                chart(s,quantity,I.kmz(s))
        except (FileNotFoundError,KeyError):
            st.warning("No matching published data available. Select the historical example or run the rainfall workflow. No demo substituted.")
        except Exception as e:st.error(f"Rainfall data unavailable: {e}")
    body()

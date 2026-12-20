"""Streamlit frontend: no globe or WebGL dependency."""
import csv, io, pathlib
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from .space_radiation_live import DATA,STREAMS,UNITS,SLOTS, observations,series,latest_rows,read,refresh,freshness,age_minutes,iso,now
from .space_radiation_kml import kmz,NOTE
ARCHIVE=DATA/"historical"/"goes_20261219.json"

def table(rows):
    return pd.DataFrame([{k:r[k] for k in ("time_tag","satellite","role","species","energy","flux","unit")} for r in rows])
def csvdata(rows):
    return table(rows).to_csv(index=False).encode("utf-8")
@st.cache_data(ttl=900,show_spinner="Fetching NOAA feeds...")
def _direct():
    # Do not write an app server's persistent/shared repository.
    from .space_radiation_live import FILES,BASE,download,build
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as e:
        raw=dict(e.map(lambda item:(item[0],download(BASE+item[1])),FILES.items()))
    return build(raw)
def _choose():
    source=st.radio("Data source",["Packaged historical NOAA","Latest workflow snapshot","Fetch current NOAA (15-minute cache)"], horizontal=True)
    try:
        if source.startswith("Fetch"):return _direct(),source
        p=ARCHIVE if source.startswith("Packaged") else DATA/"latest"/"snapshot.json"
        if not p.exists():
            st.warning("Latest archive not present; run the GitHub workflow or select historical mode.");return None,source
        return read(p),source
    except Exception as e:
        st.error(f"Provider/archive unavailable: {type(e).__name__}. Choose the packaged historical source.");return None,source

def page(kind=None):
    titles={None:"GOES space radiation explorer","protons":"GOES integral proton flux","electrons":"GOES integral electron flux","status":"Space radiation data status"}
    st.title(titles[kind]);st.caption("NOAA SWPC / GOES — observations at geostationary spacecraft")
    st.warning("Particle flux is not dose, a surface radiation field, or evidence of a nuclear leakage event. This research dashboard does not issue emergency alerts.")
    st.markdown("[Official proton flux](https://www.spaceweather.gov/products/goes-proton-flux) · [Electron flux](https://www.spaceweather.gov/products/goes-electron-flux) · [NOAA SWPC](https://www.swpc.noaa.gov/)")
    d,source=_choose()
    if d is None:return
    historical=source.startswith("Packaged")
    st.caption(f"Archive retrieved {d['retrieved_at']} · UTC · {source}")
    if historical:st.info("Historical NOAA snapshot, not live measurements.")
    statuses=[]
    for k in STREAMS:
        m=d["feeds"][k]["meta"]
        statuses.append(dict(feed=k,rows=m["rows"],first_utc=m["first"],latest_utc=m["last"],
                             status="historical" if historical else freshness(m["last"]), rejected=str(m["rejected"])))
    if not historical and any(x["status"]!="recent" for x in statuses):st.warning("At least one feed is not recent. Inspect timestamps and official SWPC reports.")
    if kind=="status":
        st.dataframe(statuses,use_container_width=True);st.json({k:v["meta"] for k,v in d["feeds"].items()});return
    species=kind or st.radio("Particles",["protons","electrons"],horizontal=True)
    rows=observations(d,species)
    channels=sorted({r["energy_mev"] for r in rows})
    target=10 if species=="protons" else 2
    energy=st.selectbox("Integral energy threshold (MeV)",channels,index=channels.index(target) if target in channels else 0,format_func=lambda v:f"≥ {v:g}")
    roles=st.multiselect("Provider streams",["primary","secondary"],default=["primary","secondary"])
    rows=[r for r in rows if r["energy_mev"]==energy and r["role"] in roles]
    if not rows:st.info("No matching observations.");return
    log=st.checkbox("Logarithmic flux axis",value=True)
    groups=series(rows);f=go.Figure()
    for (role,sat,sp,en),rs in groups.items():
        # Explicit missing time gaps, and suppress nonpositive values only from logarithmic chart.
        xs=[];ys=[];prev=None
        for r in rs:
            t=pd.Timestamp(r["time_tag"])
            if prev is not None and (t-prev).total_seconds()>450:xs.append(prev+pd.Timedelta(minutes=5));ys.append(None)
            xs.append(t);ys.append(r["flux"] if not log or r["flux"]>0 else None);prev=t
        f.add_scatter(x=xs,y=ys,mode="lines",connectgaps=False,name=f"GOES-{sat} · {role}")
    f.update_layout(height=460,xaxis_title="UTC",yaxis_title=UNITS[species],yaxis_type="log" if log else "linear",legend_title="Satellite / feed")
    st.plotly_chart(f,use_container_width=True)
    last=latest_rows(rows)
    st.subheader("Latest observation in each selected series")
    st.dataframe(table(last),use_container_width=True)
    if not historical:
        for r in last:
            if freshness(r["time_tag"])!="recent":st.caption(f"GOES-{r['satellite']} {r['role']}: {freshness(r['time_tag'])}")
    st.download_button("Download selected CSV",csvdata(rows),f"GOES_{species}_{energy:g}MeV.csv","text/csv")
    st.caption(NOTE)
    try:
        b,n=kmz(d,species,True)
        st.download_button("Download standard-channel Google Earth timeline KMZ",b,f"goes_{species}.kmz","application/vnd.google-earth.kmz")
        st.caption(f"KMZ contains {n} reference-channel observations (protons ≥10 MeV or electrons ≥2 MeV), independent of current filters.")
    except ValueError as e:st.info(str(e))
    with st.expander("Source, validation and timestamps"):st.dataframe(statuses,use_container_width=True)

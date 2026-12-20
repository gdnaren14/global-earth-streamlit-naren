from datetime import datetime,timezone
import streamlit as st
import numpy as np
from .wave_swell import ROOT,KEYS,LABELS,unit,load
from .wave_swell_render import REGIONS,plot,probe,kmz
def page():
    st.title("Global ocean waves and swell")
    st.caption("NOAA GFS-Wave • archived model grid and forecast timeline • global & Indian Ocean")
    st.info("Research model visualization, not live buoy measurements, a coastal inundation model, or an official marine warning. Significant wave height is not maximum individual wave height.")
    st.markdown("[NOAA WAVEWATCH III data access](https://polar.ncep.noaa.gov/waves/download2.shtml) · [NOAA wave detail](https://www.weather.gov/akq/wavedetail)")
    mode=st.radio("Data source",["Packaged historical model","Latest published model"],horizontal=True)
    if mode.startswith("Packaged"):
        opts=sorted(p.name for p in (ROOT/"history").glob("*") if (p/"manifest.json").exists())
        if not opts:st.error("Historical wave archive not installed.");return
        root=ROOT/"history"/st.selectbox("Model cycle",opts,index=len(opts)-1)
    else:root=ROOT/"latest"
    try:frames,manifest=load(root)
    except (ValueError,OSError,KeyError) as e:st.error(f"Archive unavailable or invalid: {e}. Run the wave/swell update workflow. No demo data substituted.");return
    first=frames[min(frames)][3]
    st.caption(f"Source {first['source']} · initialized {first['run_time']} · native grid 0.25°; display grid {first['resolution_deg']}°")
    if mode.startswith("Latest"):
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(first['run_time'])).total_seconds()/3600
        if age>24:st.warning(f"Latest published model is {age:.0f} hours old. Check official products.")
    k=st.selectbox("Scientific layer",list(LABELS),format_func=LABELS.get)
    region=st.selectbox("Map region",list(REGIONS))
    leads=sorted(frames)
    lead=st.select_slider("Forecast lead (hours)",options=leads,value=leads[0]) if len(leads)>1 else leads[0]
    bundle=frames[lead];x,y,f,m=bundle
    st.caption(f"Valid {m['valid_time']} · {'analysis / lead 0' if lead==0 else f'forecast +{lead} h'} · source grid masks preserved")
    valid=f[k][np.isfinite(f[k])]
    a,b,c=st.columns(3);a.metric("Valid cells",f"{len(valid):,}")
    b.metric("Minimum",f"{valid.min():.2f} {unit(k)}" if len(valid) else "Missing")
    c.metric("Maximum",f"{valid.max():.2f} {unit(k)}" if len(valid) else "Missing")
    if k.endswith("direction"):st.caption("Color = direction FROM true north, arrows point TOWARD propagation. Direction extrema are circular, not exposure or intensity statistics.")
    st.caption("Swell 1–3 are provider sequence partitions; primary wave period/direction are separate fields. Do not add partition heights directly.")
    animate=st.checkbox("Enable forecast timeline playback (available model frames)",value=False,disabled=len(frames)<2)
    if animate:st.caption("Discrete model snapshots; no interpolation or wave-crest tracking. Arrows are disabled during timeline playback.")
    st.plotly_chart(plot(frames,lead,k,region,animate),use_container_width=True)
    if animate:st.info("The point readout and single-time download below remain tied to the selected Streamlit forecast lead, not the playback cursor.")
    st.subheader("Point inspection")
    p,q=st.columns(2)
    lat=p.number_input("Latitude",min_value=-90.0,max_value=90.0,value=12.0,step=0.25)
    lon=q.number_input("Longitude",min_value=-180.0,max_value=180.0,value=70.0,step=0.25)
    yy,xx,data=probe(bundle,lat,lon)
    st.write(f"Nearest grid center: {yy:.2f}° N (signed), {xx:.2f}° E (signed). Missing remains missing; no relocation to a wet cell.")
    st.dataframe([{"Quantity":LABELS[j],"Value":data[j],"Unit":unit(j)} for j in LABELS],hide_index=True,use_container_width=True)
    st.download_button("Download selected time KMZ",kmz({lead:bundle},k),f"{m['cycle']}_f{lead:03}_{k}.kmz",mime="application/vnd.google-earth.kmz")
    if len(frames)>1:st.download_button("Download time-stamped KMZ timeline",kmz(frames,k),f"{m['cycle']}_{k}_timeline.kmz",mime="application/vnd.google-earth.kmz")

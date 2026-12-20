"""Streamlit SVG charts; Earth-coordinate overlays are deliberately not inferred."""
import datetime as dt
import streamlit as st
import plotly.graph_objects as go
from .nasa_omni_loader import ARCHIVE,DOCS,GROUPS,UNITS,read,fetch,csv_bytes

LABELS={"speed_kms":"Solar wind bulk speed","proton_density_cm3":"Proton density",
 "proton_temperature_k":"Proton temperature","pressure_npa":"Solar wind flow pressure",
 "b_scalar_nt":"Average field magnitude","b_vector_mag_nt":"Magnitude of averaged field vector",
 "bx_gse_nt":"Bx (GSE)","by_gse_nt":"By (GSE)","bz_gse_nt":"Bz (GSE)",
 "by_gsm_nt":"By (GSM)","bz_gsm_nt":"Bz (GSM)","electric_field_mvm":"Electric field (OMNI)",
 "vx_gse_kms":"Vx (GSE, derived)","vy_gse_kms":"Vy (GSE, derived)","vz_gse_kms":"Vz (GSE, derived)",
 "kp":"Kp (encoded tenths)","dst_nt":"Dst","ae_nt":"AE","ap":"ap","al_nt":"AL","au_nt":"AU",
 "f107_sfu":"F10.7 solar radio flux","alpha_proton_ratio":"Alpha/proton number ratio",
 "plasma_beta":"Plasma beta","alfven_mach":"Alfvén Mach number","magnetosonic_mach":"Magnetosonic Mach number"}
@st.cache_data(max_entries=8,show_spinner=False)
def cached_read(path,modified):
    return read(path)
@st.cache_data(ttl=21600,max_entries=4,show_spinner=False)
def cached_fetch(year):
    _,rs,m=fetch(year);return rs,m

def paths():
    return sorted(ARCHIVE.glob("historical/*.zip"))+sorted(ARCHIVE.glob("refreshed/*.zip"))
def source_title(name):
    st.title(name)
    st.info("NASA OMNI2 hourly near-Earth archive, not instantaneous telemetry, radiation dose, or geographically resolved surface observations.")
    st.markdown("[OMNI2 documentation]("+DOCS+")")
def status():
    source_title("NASA OMNI data status")
    for p in paths():
        try:_,m=cached_read(str(p),p.stat().st_mtime_ns)
        except Exception as e:st.error(f"{p.name}: {e}");continue
        st.subheader(str(p.relative_to(ARCHIVE)))
        st.caption(f"Retrieved UTC: {m['retrieved_utc']} · source SHA-256: {m['raw_sha256']}")
        st.json(m["stats"])
        st.dataframe([{"Field":LABELS.get(k,k),"Unit":UNITS[k],**v} for k,v in m["coverage"].items()],hide_index=True)
        with st.expander("Provider provenance"):st.json(m)
    if not paths():st.warning("No archives installed. Merge the supplied data directory or query NASA.")
def choose():
    mode=st.radio("Source",["Installed archive","Fetch NASA annual archive"],horizontal=True)
    if mode=="Installed archive":
        pp=paths()
        if not pp:st.warning("No installed archive.");return None
        p=st.selectbox("Archive",pp,format_func=lambda p:str(p.relative_to(ARCHIVE)))
        try:return cached_read(str(p),p.stat().st_mtime_ns)
        except Exception as e:st.error(f"Invalid archive: {e}");return None
    year=st.number_input("Year (UTC)",min_value=1963,max_value=dt.datetime.now(dt.timezone.utc).year,value=dt.datetime.now(dt.timezone.utc).year)
    if st.button("Fetch published OMNI2 archive"):
        try:
            with st.spinner("Downloading NASA annual file…"):rs,m=cached_fetch(int(year))
            st.session_state["omni_year_result"]=(int(year),rs,m)
        except Exception as e:
            st.error(f"NASA file unavailable: {e}. Use an installed archive.");return None
    r=st.session_state.get("omni_year_result")
    return (r[1],r[2]) if r and r[0]==year else None

def chart(rows,key):
    f=go.Figure(go.Scatter(x=[r["timestamp"] for r in rows],y=[r[key] for r in rows],mode="markers",
                           marker={"size":4,"color":"#1681a4"},name=LABELS.get(key,key),connectgaps=False))
    f.update_layout(height=330,xaxis_title="Hour start (UTC)",yaxis_title=UNITS[key],margin={"l":45,"r":20,"t":25,"b":45})
    if key=="bz_gsm_nt":f.add_hline(y=0,line_dash="dash",line_color="#888888")
    st.plotly_chart(f,use_container_width=True)
def vector_view(rows):
    rr=[r for r in rows if all(r[k] is not None for k in ("vx_gse_kms","vy_gse_kms","vz_gse_kms"))]
    if not rr:st.caption("No valid speed and flow angles for derived velocity vectors.");return
    st.subheader("Derived solar wind velocity vector")
    r=st.selectbox("UTC hour",rr,format_func=lambda a:a["timestamp"])
    vx,vy,vz=[r[k] for k in ("vx_gse_kms","vy_gse_kms","vz_gse_kms")]
    f=go.Figure(go.Scatter(x=[0,vx],y=[0,vy],mode="lines+markers",line={"width":4},
                          marker={"size":[9,12],"color":["#777777","#1681a4"]}))
    bound=max(abs(vx),abs(vy),1)*1.15
    f.update_layout(height=400,xaxis={"range":[-bound,bound],"title":"GSE X (km/s; + toward Sun)"},
                    yaxis={"range":[-bound,bound],"title":"GSE Y (km/s)","scaleanchor":"x"})
    st.plotly_chart(f,use_container_width=True)
    st.caption(f"Vx={vx:.1f}, Vy={vy:.1f}, Vz={vz:.1f} km/s. Endpoint = velocity component vector relative to origin; not a geographical location or spacecraft trajectory.")
def page(group=None):
    source_title("NASA OMNI2 | Solar wind explorer" if group is None else group+" | NASA OMNI2")
    selected=choose()
    if selected is None:return
    rows,meta=selected
    year=meta["year"];lo=dt.date(year,1,1);hi=dt.date(year,12,31)
    fields=GROUPS[group] if group else ("speed_kms","proton_density_cm3","bz_gsm_nt","pressure_npa","kp","dst_nt")
    if group is None:
        # Start with a window where the latest available principal plasma/IMF series overlap.
        preferred=[meta["coverage"][k]["last_utc"] for k in ("speed_kms","bz_gsm_nt") if meta["coverage"][k]["last_utc"]]
        last_utc=min(preferred) if preferred else max((meta["coverage"][k]["last_utc"] for k in fields if meta["coverage"][k]["last_utc"]),default=None)
    else:
        last_utc=max((meta["coverage"][k]["last_utc"] for k in fields if meta["coverage"][k]["last_utc"]),default=None)
    if not last_utc:st.warning("No valid parameters in this archive for the selected application.");return
    last=dt.date.fromisoformat(last_utc[:10])
    if year==2024:default=(dt.date(2024,5,9),dt.date(2024,5,13))
    else:default=(max(lo,last-dt.timedelta(days=6)),last)
    rng=st.date_input("UTC date range (inclusive)",default,min_value=lo,max_value=hi)
    if not isinstance(rng,(list,tuple)) or len(rng)!=2:st.caption("Select both dates.");return
    start,end=rng
    if start>end:st.error("Invalid range");return
    part=[r for r in rows if start.isoformat()<=r["timestamp"][:10]<=end.isoformat()]
    if not part:st.warning("No hourly records in selected dates.");return
    opts=[k for k in fields if any(r[k] is not None for r in part)]
    st.caption(f"Archive year {year} · {len(part)} hourly slots in selected range · retrieved {meta['retrieved_utc']}")
    if not opts:st.warning("Only missing values for this selection.");return
    defaults=opts[:min(3,len(opts))]
    keys=st.multiselect("Parameters",opts,default=defaults,format_func=lambda k:f"{LABELS.get(k,k)} ({UNITS[k]})")
    for k in keys:
        v=[r[k] for r in part if r[k] is not None]
        st.subheader(LABELS.get(k,k))
        st.caption(f"{len(v)}/{len(part)} non-missing hours · min {min(v):.3g}, max {max(v):.3g} {UNITS[k]}")
        chart(part,k)
    if group in (None,"Solar wind"):vector_view(part)
    st.caption("Kp is a 3-hour index encoded as tenths (0.3, 0.7, etc.) and repeated in hourly rows. Dst/AE may be provisional/quick-look. No interpolation or safety assessment.")
    st.download_button("Download selected interval CSV",csv_bytes(part),f"omni2_{start}_{end}.csv","text/csv")
    with st.expander("Provider and per-field coverage"):st.json(meta)

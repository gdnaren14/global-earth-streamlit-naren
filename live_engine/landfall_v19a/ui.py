from pathlib import Path
from datetime import datetime, timezone
import json,csv,io,math
import streamlit as st
import plotly.graph_objects as go
from .engine import Land,parse_tracks,crossings,records_csv,time_utc
from .snapshot import load_bundle
from .export import kml_track

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data"/"cyclone_landfall"
MAX_UPLOAD=60_000_000

def uploaded(file):
    b=file.getvalue()
    if len(b)>MAX_UPLOAD: raise ValueError("File exceeds 60 MB")
    return b

@st.cache_data(ttl=300,show_spinner=False)
def parse_cached(b,fmt):
    return parse_tracks(b.decode("utf-8-sig"),fmt)

@st.cache_resource(show_spinner=False,max_entries=4)
def land_cached(b):
    return Land(json.loads(b))

def rain_points(text):
    result=[]
    for i,r in enumerate(csv.DictReader(io.StringIO(text))):
        if i>=10000: raise ValueError("Rainfall upload exceeds 10,000 points")
        lat,lon,val=map(float,(r["lat"],r["lon"],r["rain_mm"]))
        start,end=time_utc(r["start_utc"]),time_utc(r["end_utc"])
        if not all(math.isfinite(x) for x in (lat,lon,val)) or not (-90<=lat<=90 and -180<=lon<=180 and val>=0 and end>start and r["source"].strip()):
            raise ValueError("Invalid rainfall row")
        result.append((lat,lon,val,start,end,r["source"]))
    return result

def plot(fixes,events,land,step_gap,rain):
    fig=go.Figure()
    xs=[];ys=[]
    for rings,_ in land.polygons:
        for ring in rings:
            # Keep all vertices; None breaks separate rings.
            xs.extend(x for x,y in ring.p);ys.extend(y for x,y in ring.p);xs.append(None);ys.append(None)
    fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line=dict(color="#94a3b8",width=0.7),name="Land mask",hoverinfo="skip"))
    xs=[];ys=[]
    for i,f in enumerate(fixes):
        if i and (abs(f.lon-fixes[i-1].lon)>180 or (f.time-fixes[i-1].time).total_seconds()>3600*step_gap):xs.append(None);ys.append(None)
        xs.append(f.lon);ys.append(f.lat)
    fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line=dict(color="#0f766e",width=2,dash="dash" if fixes[0].kind=="forecast" else "solid"),name=fixes[0].kind.title()))
    fig.add_trace(go.Scatter(x=[f.lon for f in fixes],y=[f.lat for f in fixes],mode="markers",marker=dict(size=7,color="#0f766e"),
        text=[f"{f.time.isoformat()} | wind {f.wind_kt} kt | pressure {f.pressure_hpa} hPa" for f in fixes],hovertemplate="%{text}<extra></extra>",name="Track fixes"))
    if rain:
        fig.add_trace(go.Scatter(x=[r[1] for r in rain],y=[r[0] for r in rain],mode="markers",marker=dict(size=12,color=[r[2] for r in rain],colorscale="Blues",colorbar=dict(title="mm"),showscale=True),
          text=[f"{r[2]} mm | {r[3]} to {r[4]} | {r[5]}" for r in rain],hovertemplate="%{text}<extra></extra>",name="Uploaded rainfall"))
    fig.add_trace(go.Scatter(x=[e.lon for e in events],y=[e.lat for e in events],mode="markers",marker=dict(symbol="diamond",size=13,color="#d97706"),text=[e.time.isoformat() for e in events],hovertemplate="Estimated UTC %{text}<extra></extra>",name="Estimated crossings"))
    fig.update_layout(height=550,margin=dict(l=20,r=20,t=15,b=20),xaxis=dict(title="Longitude",range=[-180,180]),yaxis=dict(title="Latitude",range=[-90,90],scaleanchor="x",scaleratio=1),legend=dict(orientation="h"))
    if max(f.lon for f in fixes)-min(f.lon for f in fixes)<120:
        fig.update_xaxes(range=[max(-180,min(f.lon for f in fixes)-12),min(180,max(f.lon for f in fixes)+12)])
        fig.update_yaxes(range=[max(-90,min(f.lat for f in fixes)-12),min(90,max(f.lat for f in fixes)+12)])
    return fig

def page():
    st.title("Global cyclone landfall explorer")
    st.caption("LIVE-V1.9A · research visualization, not a warning service")
    st.warning("Estimated track intersections are not official landfall forecasts. For safety decisions consult your regional meteorological authority.")
    mode=st.radio("Dataset",["Provider: recent-active","Provider: last 3 years","Upload IBTrACS CSV","Upload normalized track CSV","Synthetic demonstration"])
    try:
        demo=mode=="Synthetic demonstration"
        if demo:
            st.info("Synthetic events and artificial land mask — not real weather or India coastline.")
            b=(DATA/"demo/demo_tracks.csv").read_bytes();fmt="normalized"
            lb=(DATA/"demo/demo_land.geojson").read_bytes()
        else:
            if mode.startswith("Provider"):
                name="active" if "recent-active" in mode else "recent"
                b,meta=load_bundle(DATA/"provider",name);fmt="ibtracs"
                st.caption(f"Retrieved UTC: {meta['retrieved_utc']} · newest fix: {meta['last_fix_utc']} · source: {meta['source']}")
                age=(datetime.now(timezone.utc)-time_utc(meta["retrieved_utc"])).total_seconds()/3600
                if age>24 or age<0: st.warning("Snapshot retrieval time is stale or invalid; not live.")
            else:
                f=st.file_uploader("Track CSV",type=["csv"])
                if not f: return
                b=uploaded(f);fmt="ibtracs" if mode=="Upload IBTrACS CSV" else "normalized"
            l=st.file_uploader("Optional replacement land polygons (GeoJSON, WGS84)",type=["geojson","json"])
            if l: lb=uploaded(l);st.caption("Using user-provided land geometry; accuracy and coverage unverified.")
            else: lb,lmeta=load_bundle(DATA/"provider","land");st.caption("Coast mask: Natural Earth 1:50m")
        tracks,rejected=parse_cached(b,fmt)
        if rejected:st.warning(f"{rejected} invalid or conflicting rows excluded.")
        if not tracks:st.info("No usable storm tracks in this snapshot. This does not establish absence of hazards.");return
        lands=land_cached(lb)
        basins=sorted({f[0].basin or "Unknown" for f in tracks.values()})
        basin=st.selectbox("Basin",["All"]+basins)
        keys=[k for k,t in tracks.items() if basin=="All" or (t[0].basin or "Unknown")==basin]
        keys.sort(key=lambda k: tracks[k][-1].time,reverse=True)
        key=st.selectbox("Storm / track",keys,format_func=lambda k:f"{tracks[k][0].name or k[0]} | {k[0]} | {k[1]} | {tracks[k][-1].time.date()}"+(f" | issue {k[2]}" if k[2] else ""))
        fixes=tracks[key]
        st.write(f"Track type: **{fixes[0].kind}** · source: {fixes[0].source} · {len(fixes)} fixes")
        if key[2]: st.caption(f"Forecast issue UTC: {key[2]} — uploaded, not independently authenticated.")
        if fixes[0].kind=="synthetic" and not demo: st.warning("Uploaded track labeled synthetic.")
        reg=st.file_uploader("Optional regional/state polygons (GeoJSON with name or NAME_1)",type=["geojson","json"],key="regions")
        regions=land_cached(uploaded(reg)) if reg else None
        step=st.select_slider("Track sampling distance (km)",[1,2,5,10,20,50],value=10)
        gap=st.slider("Maximum gap between fixes (hours)",1,48,12)
        events,skipped=crossings(fixes,lands,step,gap,regions)
        if skipped: st.warning(f"{skipped} track intervals skipped for gaps or invalid geometry.")
        a,bcol,c=st.columns(3)
        a.metric("Track fixes",len(fixes));bcol.metric("Estimated sea-to-land crossings",len(events))
        winds=[f.wind_kt for f in fixes if f.wind_kt is not None]; c.metric("Peak reported wind",f"{max(winds):g} kt" if winds else "Unavailable")
        st.caption("WMO wind averaging periods vary by agency; comparison across basins is not standardized.")
        rain=[]
        if demo:
            if st.checkbox("Show synthetic rainfall samples"): rain=rain_points((DATA/"demo/demo_rainfall.csv").read_text())
        else:
            rf=st.file_uploader("Optional rainfall point CSV (lat,lon,rain_mm,start_utc,end_utc,source)",type=["csv"],key="rain")
            if rf:
                rain=rain_points(uploaded(rf).decode("utf-8-sig"))
                rain=[r for r in rain if r[3]<=fixes[-1].time and r[4]>=fixes[0].time]
                st.caption("Uploaded rainfall samples overlapping the track interval; not an interpolated rain field.")
        st.plotly_chart(plot(fixes,events,lands,gap,rain),use_container_width=True)
        st.caption("Great-circle sampling; small islands may be missed. Source fix intervals are shown, not statistical confidence intervals. Inland water boundaries may be counted; no official impact classification.")
        if events:
            rows=[e.record() for e in events]
            st.dataframe(rows,use_container_width=True)
            st.download_button("Download estimated crossings CSV",records_csv(rows),"estimated_crossings.csv","text/csv")
        else:st.info("No crossing detected with the selected mask and sampling settings. This is not a no-landfall guarantee.")
        st.dataframe([dict(time_utc=f.time.isoformat(),lat=f.lat,lon=f.lon,wind_kt=f.wind_kt,pressure_hpa=f.pressure_hpa,source=f.source,track_type=f.track_type) for f in fixes],use_container_width=True)
        st.download_button("Download Google Earth KML",kml_track(fixes,events,"Synthetic fixture" if demo else "Selected uploaded/provider track",gap),"cyclone_landfall.kml","application/vnd.google-earth.kml+xml")
        st.markdown("[Official NHC active KML (regional)](https://www.nhc.noaa.gov/gis/activekml.php) · [NOAA IBTrACS](https://www.ncei.noaa.gov/products/international-best-track-archive)")
    except (ValueError,OSError,KeyError,TypeError,UnicodeError) as e:
        st.error(f"Data cannot be loaded: {e}")
        st.info("Run the Update cyclone landfall V1.9A workflow or upload valid data. Synthetic demonstration is available separately.")

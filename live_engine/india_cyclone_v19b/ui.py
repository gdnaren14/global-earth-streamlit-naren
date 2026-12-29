from datetime import datetime,timezone
from pathlib import Path
import json,zipfile,hashlib
import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from .engine import (parse,PreparedLand,state_features,summary,monthly,season_counts,analyze,state_counts,ni_runs,basin_origin,COAST_GROUPS,records_csv)
from .snapshot import load
from .export import export_track,kmz

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data"/"india_cyclone"
@st.cache_data(show_spinner=False,max_entries=4)
def parsed(data,mode):return parse(data.decode("utf-8-sig"),mode)
@st.cache_resource(show_spinner=False,max_entries=4)
def mask(data):return PreparedLand(json.loads(data))
def upload_bytes(f):
    b=f.getvalue()
    if len(b)>100_000_000:raise ValueError("File too large")
    return b

def plot(points,rows,land,states,gap):
    fig=go.Figure()
    for geo,label,color in [(land,"Land mask","#94a3b8"),(states,"Coastal state polygons","#b58955")]:
        xs=[];ys=[]
        for rings,_ in geo.polygons:
            x1,y1,x2,y2=rings[0].box
            if x2<50 or x1>105 or y2<-5 or y1>40:continue
            for ring in rings:
                xs.extend([p[0] for p in ring.p]+[None]);ys.extend([p[1] for p in ring.p]+[None])
        fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line=dict(color=color,width=.7),name=label,hoverinfo="skip"))
    for idx,run in enumerate(ni_runs(points)):
        xs=[];ys=[]
        for i,p in enumerate(run):
            if i and ((p.time-run[i-1].time).total_seconds()>gap*3600 or abs(p.lon-run[i-1].lon)>180):xs.append(None);ys.append(None)
            xs.append(p.lon);ys.append(p.lat)
        fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line=dict(color="#0e7490",width=2,dash="dash" if points[0].kind=="forecast" else "solid"),name=points[0].kind,showlegend=idx==0))
        fig.add_trace(go.Scatter(x=[p.lon for p in run],y=[p.lat for p in run],mode="markers",marker=dict(color="#0e7490",size=7),
                     text=[f"{p.time.isoformat()} | {p.subbasin} | wind {p.wind_kt} kt | pressure {p.pressure_hpa} hPa" for p in run],hovertemplate="%{text}<extra></extra>",name="Fixes",showlegend=idx==0))
    fig.add_trace(go.Scatter(x=[r["lon"] for r in rows],y=[r["lat"] for r in rows],mode="markers",marker=dict(symbol="diamond",size=12,color=["#d97706" if r["classification"]=="Classified" else "#64748b" for r in rows]),
                             text=[r["state"]+" | "+r["time"] for r in rows],hovertemplate="Estimated crossing: %{text}<extra></extra>",name="Estimated crossings"))
    fig.update_layout(height=560,margin=dict(l=10,r=10,b=10,t=15),xaxis=dict(title="Longitude",range=[50,105]),yaxis=dict(title="Latitude",range=[-5,40],scaleanchor="x",scaleratio=1))
    return fig

def page():
    st.title("Indian coastal cyclone explorer")
    st.caption("LIVE-V1.9B · North Indian Ocean research")
    st.warning("Not an official warning or landfall forecast. Consult [IMD RSMC New Delhi](https://rsmcnewdelhi.imd.gov.in/) for current advisories.")
    mode=st.radio("Data source",["Provider: recently active","Provider: historical archive","Upload IBTrACS CSV","Upload normalized advisory / track CSV","Synthetic demonstration"])
    try:
        demo=mode=="Synthetic demonstration"
        if demo:
            st.info("Artificial land polygons, state labels and storm tracks used solely for engineering validation. Not actual Indian boundaries or weather.")
            d=DATA/"demo";b=(d/"demo_tracks.csv").read_bytes();fmt="normalized"
            l=(d/"demo_land.geojson").read_bytes();s=(d/"demo_states.geojson").read_bytes()
        else:
            if mode.startswith("Provider"):
                name="active" if mode.endswith("active") else "archive"
                data,m=load(DATA/"provider"/(name+".zip"),["tracks.csv"]);b=data["tracks.csv"];fmt="normalized"
                st.caption(f"Source: {m['source']} | Retrieved UTC {m['retrieved_utc']} | Latest NI fix UTC: {m['latest_ni_fix_utc']}")
                age=(datetime.now(timezone.utc)-datetime.fromisoformat(m["retrieved_utc"])).total_seconds()/3600
                if name=="active" and not 0<=age<=24:st.warning("Active acquisition is stale or clock is invalid.")
                if m["rejected_rows"]:st.warning(f"Provider parse excluded {m['rejected_rows']} invalid or conflicting rows.")
            else:
                f=st.file_uploader("Track CSV",type="csv")
                st.download_button("Normalized advisory CSV template",(DATA/"demo/IMD_forecast_import_template.csv").read_bytes(),"imd_import_template.csv","text/csv")
                if not f:return
                b=upload_bytes(f);fmt="ibtracs" if mode=="Upload IBTrACS CSV" else "normalized"
                st.caption("Uploaded records are not authenticated by this application; preserve the issue UTC and official source.")
            with st.expander("Optional replacement boundaries"):
                lf=st.file_uploader("Land polygon GeoJSON",type=["json","geojson"],key="land")
                sf=st.file_uploader("Indian ADM1 GeoJSON",type=["json","geojson"],key="states")
            if lf and sf:l,s=upload_bytes(lf),upload_bytes(sf);st.warning("Using uploaded, unverified boundary layers.")
            else:
                data,m=load(DATA/"provider"/"geometry.zip",["land.geojson","states.geojson"])
                l=upload_bytes(lf) if lf else data["land.geojson"]
                s=upload_bytes(sf) if sf else data["states.geojson"]
                st.caption(f"Geometry sources: Natural Earth and geoBoundaries (India ADM1); license: {m.get('boundary_license')}; geometry downloaded {m['retrieved_utc']}")
                if lf or sf:st.warning("One geometry layer is user supplied and unverified.")
        tracks,rejected=parsed(b,fmt)
        if rejected:st.warning(f"{rejected} invalid/conflicting fixes excluded.")
        if not tracks:st.info("No usable North Indian records. This is not an all-clear.");return
        land=mask(l);states_json,names=state_features(json.loads(s));states=mask(json.dumps(states_json,separators=(",",":")).encode())
        st.caption("Coastal boundary labels available: "+", ".join(names))
        kinds=sorted({k[1] for k in tracks});kind=st.selectbox("Record type",kinds)
        if kind=="synthetic" and not demo:st.warning("Uploaded records labeled synthetic.")
        scoped={k:t for k,t in tracks.items() if k[1]==kind}
        origin=st.selectbox("First North Indian fix sub-basin",["All","Arabian Sea","Bay of Bengal","Unknown / other NI"])
        scoped={k:t for k,t in scoped.items() if origin=="All" or basin_origin(t)==origin}
        if not scoped:st.info("No tracks match the filters.");return
        years=[next(p.time.year for p in t if p.basin=="NI") for t in scoped.values()]
        c1,c2=st.columns(2)
        available=list(range(min(years),max(years)+1))
        first=c1.selectbox("First NI fix year from",available,index=0)
        last=c2.selectbox("Through",available,index=len(available)-1)
        if first>last:st.warning("Select an ordered year range.");return
        scoped={k:t for k,t in scoped.items() if first<=next(p.time.year for p in t if p.basin=="NI")<=last}
        if not scoped:st.info("No tracks for that period.");return
        step=st.select_slider("Crossing sampling distance (km)",options=[1,2,5,10,20],value=5)
        gap=st.slider("Maximum reporting gap (hours)",1,48,12)
        probe=st.slider("On-track inland classification probe (km)",0,10,5)
        t1,t2=st.tabs(["Track explorer","Seasonal archive statistics"])
        with t1:
            keys=sorted(scoped,key=lambda k:scoped[k][-1].time,reverse=True)
            key=st.selectbox("Storm / forecast issue",keys,format_func=lambda k:f"{scoped[k][0].name or k[0]} | {k[0]} | {k[2] or 'no issue'}")
            points=scoped[key]
            rows,_,skipped=analyze(points,land,states,step,gap,probe)
            cols=st.columns(3);cols[0].metric("NI track fixes",sum(p.basin=="NI" for p in points))
            cols[1].metric("Estimated land entries",len(rows));cols[2].metric("Classified coastal entries",sum(r["classification"]=="Classified" for r in rows))
            st.caption(f"Source: {points[0].source} · issue: {points[0].issue} · skipped intervals: {skipped}. WMO wind averaging periods can differ by agency.")
            st.plotly_chart(plot(points,rows,land,states,gap),use_container_width=True)
            if rows:st.dataframe(rows,use_container_width=True)
            else:st.info("No sampled land entry detected; small islands and gaps can hide crossings.")
            st.caption("Crossings are great-circle estimates between observations or uploaded forecast fixes. The source time bracket is not a confidence interval. State matches are on-track probes, not official landfall or impact classifications.")
            st.download_button("Crossings CSV",records_csv(rows),"india_estimated_crossings.csv","text/csv")
            kml=export_track(points,rows,gap)
            st.download_button("Google Earth KMZ",kmz(kml),"india_cyclone_track.kmz","application/vnd.google-earth.kmz")
            st.download_button("Google Earth KML",kml,"india_cyclone_track.kml","application/vnd.google-earth.kml+xml")
        with t2:
            if kind=="forecast":st.info("Forecast issues are excluded from historical statistics.");return
            st.caption("One storm per first NI fix, including archived disturbances; not an official cyclone climatology. Year/month refer to first NI fix, not genesis or landfall. Archive coverage and provisional quality may vary.")
            threshold=st.checkbox("Peak reported NI wind ≥34 kt only (not an IMD category)")
            sm=summary(scoped,int(first),int(last),min_wind=34 if threshold else None,kind=kind)
            sr=list(sm.values());st.metric("Tracks in selected period",len(sr))
            st.bar_chart(pd.DataFrame(monthly(sr)).set_index("month"))
            st.dataframe(season_counts(sr),use_container_width=True)
            st.download_button("Track statistics CSV",records_csv(sr),"ni_track_statistics.csv","text/csv")
            if len(sm)>100:st.info("Narrow the date range to at most 100 tracks for the coastal-entry batch.")
            elif sm:
                batch_key=(tuple(hashlib.sha256(x).hexdigest() for x in (b,l,s)),kind,origin,first,last,step,gap,probe,threshold)
                if st.button("Calculate coastal entries for selected historical tracks"):
                    all_rows=[];gaps=0
                    with st.spinner("Sampling track intersections…"):
                        for k in sm:
                            r,_,n=analyze(scoped[k],land,states,step,gap,probe);all_rows.extend(r);gaps+=n
                    st.session_state["india_v19b_batch"]=(batch_key,all_rows,gaps)
                saved=st.session_state.get("india_v19b_batch")
                if saved and saved[0]==batch_key:
                    _,all_rows,gaps=saved
                    st.caption(f"Estimated entries: {len(all_rows)} · unresolved: {sum(r['classification']!='Classified' for r in all_rows)} · skipped intervals: {gaps}")
                    st.dataframe(state_counts(all_rows),use_container_width=True)
                    st.download_button("State counts CSV",records_csv(state_counts(all_rows)),"state_crossing_counts.csv","text/csv")
                    st.download_button("Batch crossing events CSV",records_csv(all_rows),"historical_crossing_events.csv","text/csv")
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,UnicodeError,zipfile.BadZipFile) as e:
        st.error(f"Data unavailable or invalid: {e}")
        st.info("Run the V1.9B data workflow, upload valid sources, or try the separate synthetic demonstration.")

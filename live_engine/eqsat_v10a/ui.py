"""CPU-rendered seismic reports and satellite metadata dashboard."""
import json
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from . import catalogue as c,ground as g,kml,registry

@st.cache_resource
def store():
    return g.Store()

@st.cache_data(ttl=300,show_spinner=False)
def remote():
    try:
        raw,_=c.get_json(c.REPO_URL)
        return c.unwrap(raw),None
    except Exception as e:
        return None,f"{type(e).__name__}: {str(e)[:160]}"

@st.cache_data(show_spinner=False)
def coastlines():
    return json.loads((c.DATA/'coastlines.geojson').read_text())['features']

def map_base(ax):
    for f in coastlines():
        ge=f['geometry']
        lines=[ge['coordinates']] if ge['type']=='LineString' else ge['coordinates'] if ge['type']=='MultiLineString' else []
        for line in lines:
            x,y=zip(*line);ax.plot(x,y,color='#8d9cac',lw=.55,zorder=1)
    ax.set_facecolor('#edf4f8')
    ax.grid(alpha=.21)
    ax.set_xlabel('Longitude (°)');ax.set_ylabel('Latitude (°)')
    ax.set_xlim(-180,180);ax.set_ylim(-90,90)

def events_map(rows,region):
    fig,ax=plt.subplots(figsize=(10,5))
    map_base(ax)
    if region=='Peru':ax.set_xlim(-84,-67);ax.set_ylim(-20,2)
    elif region=='Chikkamagaluru':ax.set_xlim(73.5,78.1);ax.set_ylim(11.1,15.6)
    for source,color in [('USGS','#e46d30'),('NCS','#254f9b')]:
        rr=[r for r in rows if r['source']==source]
        if rr:
            ax.scatter([r['lon'] for r in rr],[r['lat'] for r in rr],s=[max(8,8*(r['mag']+1)) for r in rr],c=color,alpha=.65,label=source,zorder=3)
    if rows:ax.legend(loc='upper right')
    ax.set_title('Provider-reported epicentres · not hazard or damage footprints')
    fig.tight_layout()
    st.pyplot(fig,clear_figure=True);plt.close(fig)

def catalogue_map(a,packets):
    fig,ax=plt.subplots(figsize=(10,5.4));map_base(ax)
    colors={'SAR':'#176bca','InSAR':'#8a468e','Optical':'#269461'}
    seen=set()
    for p in packets:
        family=c.SOURCES[p['source']]['family']
        color=colors[family]
        for r in p['rows']:
            for poly in r['polygons']:
                # Outline every ring; do not shade holes as observations.
                for ring in poly:
                    x,y=zip(*ring)
                    # Avoid joining across the map at antimeridian.
                    breaks=[0]+[i for i in range(1,len(x)) if abs(x[i]-x[i-1])>180]+[len(x)]
                    for lo,hi in zip(breaks,breaks[1:]):
                        if hi-lo>=2:
                            ax.plot(x[lo:hi],y[lo:hi],color=color,lw=.8,alpha=.7,
                                label=family if family not in seen else None,zorder=3)
                            seen.add(family)
    for b in a['boxes']:
        x,y,X,Y=b
        ax.add_patch(Polygon([(x,y),(X,y),(X,Y),(x,Y)],closed=True,fill=False,edgecolor='#333333',ls='--',lw=1.3,label='Search bounds' if b==a['boxes'][0] else None,zorder=5))
    if len(a['boxes'])==1:
        x,y,X,Y=a['boxes'][0];ax.set_xlim(max(-180,x-.35),min(180,X+.35));ax.set_ylim(max(-90,y-.35),min(90,Y+.35))
    if a['event']:
        ax.scatter([a['event']['lon']],[a['event']['lat']],marker='*',s=115,c='#db391f',label='Reported epicentre',zorder=6)
    else:ax.scatter([a['center'][0]],[a['center'][1]],marker='+',s=85,c='#333',label='Study centre',zorder=6)
    ax.legend(loc='best',fontsize=8)
    ax.set_title('Actual provider catalogue footprint outlines · not deformation measurements')
    fig.tight_layout();st.pyplot(fig,clear_figure=True);plt.close(fig)

def event_panel():
    st.subheader('Reported seismic events')
    region=st.selectbox('Region',['Global','Peru','Chikkamagaluru'])
    online=st.checkbox('Refresh earthquake provider feeds while this page is open',value=True)
    hours=st.selectbox('Event time window (hours)',[24,72,168,720] if region=='Chikkamagaluru' else [24,72,168],index=2)
    minmag=st.slider('Minimum reported magnitude',-2.0,8.0,2.5,0.5)
    keys=['local_usgs','ncs'] if region=='Chikkamagaluru' else ['global']
    rows=[]
    for key in keys:
        d,label,error=store().get(key,online)
        if d:
            st.caption(f"{key}: {label} · {d['retrieved_utc']} · {g.freshness(d)}")
            st.caption(d['coverage'])
            rows.extend(g.filter_events(d,region,hours,minmag))
        else:st.warning(f'{key}: unavailable')
        if error:st.warning(f'{key}: refresh failed; last valid data retained if available ({error})')
    rows.sort(key=lambda r:r['time_utc'],reverse=True)
    st.metric('Matching agency reports (not independently deduplicated events)',len(rows))
    if not rows:st.info('No matching reports in available catalogues; this does not establish absence of seismicity.')
    events_map(rows,region)
    if rows:
        df=pd.DataFrame(rows)
        df['time_ist']=pd.to_datetime(df['time_utc'],format='ISO8601',utc=True).dt.tz_convert('Asia/Kolkata').astype(str)
        st.dataframe(df[['source','time_utc','time_ist','lat','lon','depth_km','mag','mag_type','place','status','url']],hide_index=True,use_container_width=True)
        st.download_button('Download event reports CSV',df.to_csv(index=False).encode(),'earthquake_reports.csv','text/csv')

def snapshot_panel(family=None,status_only=False):
    local,label=c.load_local()
    use_remote=st.checkbox('Check public GitHub latest snapshot every 5 minutes',value=True)
    if use_remote:
        new,error=remote()
        if new and (not local or c.timestamp(new['checked_utc'])>=c.timestamp(local['checked_utc'])):
            local,label=new,'published GitHub snapshot'
        if error:st.info('Published snapshot not yet reachable; validated local snapshot used if available. Run GitHub Actions after upload.')
    if not local:
        st.warning('No valid satellite catalogue. Run scripts/update_eqsat_v10a.py.');return
    age=(g.now()-c.timestamp(local['checked_utc'])).total_seconds()/3600
    st.caption(f"{label} · catalogue checked {local['checked_utc']} · age {age:.1f} hours")
    if age>12 or age<-.1:st.warning('Snapshot is stale or has a clock discrepancy. Actual satellite acquisition times are displayed separately.')
    st.caption('Satellite observations and derived products are not continuous earthquake observations. Metadata may predate or follow the event by days. Searches are capped, not exhaustive.')
    labels={a['id']:a['label'] for a in local['areas']}
    areaid=st.selectbox('Study area',list(labels),format_func=labels.get)
    a=next(a for a in local['areas'] if a['id']==areaid)
    if a['event']:
        ev=a['event'];st.write(f"Catalogue anchor: {ev['source']} M {ev['mag']} · {ev['time_utc']} · {ev['place']}")
        st.caption(f"Latitude {ev['lat']}, longitude {ev['lon']}, reported depth {ev['depth_km']} km. Anchor belongs to the scheduled snapshot, not the live event panel.")
    else:st.info('No catalogue earthquake anchor for this study area; rolling 30-day search.')
    choices=[s for s,v in c.SOURCES.items() if not family or v['family']==family]
    selected=st.multiselect('Satellite and product catalogues',choices,default=choices,format_func=lambda x:c.SOURCES[x]['title'])
    packets=[p for p in local['packets'] if p['region_id']==areaid and p['source'] in selected]
    status=[{'Catalogue':c.SOURCES[p['source']]['title'],'Status':p['status'],'Returned scenes':len(p['rows']),'Retrieval UTC':p['retrieved_utc'],'Query start UTC':p['query_start_utc'],'Query end UTC':p['query_end_utc'],'Result cap / pagination':p['limited'],'Error':p['error']} for p in packets]
    st.dataframe(pd.DataFrame(status),hide_index=True,use_container_width=True)
    if status_only:
        st.caption('Fetched with zero results is distinct from unavailable; it does not imply a satellite has no coverage. Retained rows retain original retrieval time.')
        return
    if not packets:st.info('Select at least one catalogue.');return
    rows=[]
    for p in packets:
        for r in p['rows']:
            item={k:v for k,v in r.items() if k!='polygons'}
            item['event_relation']=c.relation(r,a['event']);item['retrieved_utc']=p['retrieved_utc'];item['provider_status']=p['status']
            rows.append(item)
    st.metric('Returned catalogue records',len(rows))
    catalogue_map(a,packets)
    if rows:
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
        st.download_button('Download scene metadata CSV',pd.DataFrame(rows).to_csv(index=False).encode(),'scene_metadata.csv','text/csv')
    else:st.info('No matching scenes in the returned records.')
    st.download_button('Download selected KML for Google Earth Pro',kml.footprints(local,set(selected),areaid),'satellite_footprints.kml','application/vnd.google-earth.kml+xml')
    if family=='SAR':
        st.subheader('Sentinel-1 pre/post-event metadata candidates')
        st.caption('Same path, direction, beam and polarisation only. Coherence, overlap, perpendicular baseline, DEM correction and actual displacement are not verified.')
        pairs=c.pair_candidates([r for p in packets for r in p['rows']],a['event'])
        if pairs:st.dataframe(pd.DataFrame(pairs),hide_index=True,use_container_width=True)
        else:st.info('No matching pair in this bounded returned catalogue.')
    if family=='InSAR':st.info('GUNW catalogue entries are not decoded phase or displacement arrays. Use authenticated product downloads and scientific quality checks for measurement.')
    if family=='Optical':st.info('Imagery footprints only. No image pixels or damage/landslide classification have been downloaded.')

def registry_page():
    st.title('Earthquake satellite and GNSS provider registry')
    st.caption('Mission families and services, not an exhaustive spacecraft census. Portal-only rows are not automatically ingested.')
    df=pd.DataFrame(registry.REGISTRY,columns=registry.COLS)
    search=st.text_input('Filter mission, operator or application').casefold().strip()
    if search:df=df[df.apply(lambda r:search in ' '.join(map(str,r)).casefold(),axis=1)]
    st.dataframe(df,hide_index=True,use_container_width=True)
    st.download_button('Download provider registry CSV',pd.DataFrame(registry.REGISTRY,columns=registry.COLS).to_csv(index=False).encode(),'earthquake_satellite_registry.csv','text/csv')

def page(kind):
    titles={'monitor':'Earthquake satellite monitor','SAR':'Radar satellite acquisitions','Optical':'Optical satellite imagery catalogue','InSAR':'InSAR product catalogue','status':'Earthquake satellite data status'}
    if kind=='registry':registry_page();return
    st.title(titles[kind])
    st.caption('EQSAT-LIVE-V1.0A · Scientific research dashboard, not an earthquake prediction or emergency alert system.')
    if kind=='monitor':
        st.fragment(run_every='60s')(event_panel)()
        st.divider()
        st.subheader('Satellite discovery snapshot')
    @st.fragment(run_every='5m')
    def display():
        snapshot_panel(kind if kind in ('SAR','Optical','InSAR') else None,kind=='status')
    display()

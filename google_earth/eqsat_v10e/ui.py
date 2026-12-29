"""Metadata and scientific research pages, CPU-rendered, no public authentication or raw downloads."""
import io,json,shlex
from pathlib import Path
import numpy as np,pandas as pd,streamlit as st,matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from . import DATA,ROOT,catalog as c,queue,downloads,frames,science,kml
TITLES=['Sentinel-1 Product Discovery','NISAR Product Discovery','COMET LiCSAR Frame Selection','Authenticated Download Planner','Satellite Catalogue Scheduling','Regional Deformation Processing Queue','Karnataka Satellite Monitoring','Himalayan Satellite Monitoring','Global Earthquake Deformation Event Archive','GNSS and InSAR Data Fusion','Deformation Change Review Screening','Integrated Satellite Monitoring Data Status']
def load():
    d=c.local()
    if d is None:st.warning('No validated catalogue snapshot; run the update script or workflow.');return None
    st.caption('Catalogue checked UTC: '+d['checked_utc']+' · Provider actual retrieval timestamps below; bounded metadata, not live displacement.')
    return d
def packets(d,region=None,sources=None):
    return [p for p in d['packets'] if (region is None or p['region_id']==region) and (sources is None or p['source'] in sources)]
def table(p):
    st.dataframe(pd.DataFrame([{k:v for k,v in x.items() if k not in ('rows','query_box')}|{'returned_rows':len(x['rows'])} for x in p]))
def product_table(p):
    rows=[dict(region=x['region_id'],retrieved_utc=x['retrieved_utc'],packet_status=x['status'],**{k:v for k,v in r.items() if k!='polygons'}) for x in p for r in x['rows']]
    if rows:st.dataframe(pd.DataFrame(rows));st.download_button('Download metadata CSV',pd.DataFrame(rows).to_csv(index=False),'satellite_metadata.csv')
    else:st.info('No rows returned for these bounded queries. This is not proof of no satellite coverage.')
def region_map(reg,p,frame_rows=None):
    fig,ax=plt.subplots(figsize=(7,5),layout='constrained');w,s,e,n=reg['box'];ax.add_patch(Polygon([[w,s],[e,s],[e,n],[w,n]],closed=True,fill=False,edgecolor='black',linewidth=2,label='Research window'))
    colors={'sentinel1_slc':'#1479c0','nisar_gslc':'#ca6c15','nisar_gunw':'#229964'}
    for x in p:
        for r in x['rows']:
            for poly in r['polygons']:
                ring=poly[0]
                if any(abs(a[0]-b[0])>180 for a,b in zip(ring,ring[1:])):continue
                ax.add_patch(Polygon(ring,closed=True,fill=False,alpha=.35,edgecolor=colors.get(r['source'],'#9877ba'),linewidth=.7))
    for r in frame_rows or []:
        for poly in r['geometry']:ax.add_patch(Polygon(poly[0],closed=True,fill=False,edgecolor='crimson',alpha=.6,linewidth=.8))
    e0=reg.get('event')
    if e0:ax.scatter(e0['lon'],e0['lat'],marker='x',color='black',label='Reported event')
    ax.set_xlim(w-.7,e+.7);ax.set_ylim(s-.7,n+.7);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.set_title('Provider footprints, not image pixels');ax.legend(loc='best');st.pyplot(fig);plt.close(fig)
def choose(d,ids=None):
    rs=[r for r in d['regions'] if ids is None or r['id'] in ids]
    return st.selectbox('Research window',rs,format_func=lambda x:x['label'])
def frame_packet():
    p=DATA/'latest/licsar_frames.json'
    return json.loads(p.read_text()) if p.exists() else {'status':'unavailable','retrieved_utc':None,'rows':[]}
def plot_screen(delta,score,flag):
    fig,axs=plt.subplots(1,3,figsize=(11,3.5),layout='constrained')
    for ax,a,title,cm,label in zip(axs,[delta*1000,score,flag],['Median LOS change','Robust review ratio','Review mask'],['RdBu_r','viridis','gray'],['mm','ratio','flag']):
        im=ax.imshow(a,cmap=cm);ax.set_title(title);fig.colorbar(im,ax=ax,shrink=.7,label=label)
    st.pyplot(fig);plt.close(fig)
def page(k):
    st.title(TITLES[k]);st.caption('EQSAT-LIVE-V1.0E · Research metadata and geodetic review only; not earthquake early warning or prediction.')
    try:
        if k==9:
            mode=st.radio('Source',['Synthetic example','Enter reviewed collocated observations'])
            if mode=='Synthetic example':
                st.warning('SYNTHETIC GNSS and LOS values, not measured deformation.')
                g=[.013,-.006,.021];sig=[.006,.006,.012];r=pd.DataFrame({'incidence_deg':[35,38],'azimuth_deg':[78,282],'los_m':[-.025,-.009],'sigma_m':[.004,.004]})
            else:
                st.caption('Enter common-interval ENU displacement at the same location as extracted LOS; positive away; azimuth ground-to-sensor clockwise from north.')
                g=[st.number_input(n+' displacement (m)',value=0.,format='%.5f') for n in ('East','North','Up')];sig=[st.number_input(n+' sigma (m)',min_value=.0001,value=.005,format='%.5f') for n in ('East','North','Up')]
                raw=st.text_area('LOS CSV incidence_deg,azimuth_deg,los_m,sigma_m','incidence_deg,azimuth_deg,los_m,sigma_m\n')
                if not st.checkbox('I verified location, interval, sign, spatial/temporal reference, reference frame and independent error model.'):return
                r=pd.read_csv(io.StringIO(raw))
            st.dataframe(r);A=[science.look(x.incidence_deg,x.azimuth_deg) for x in r.itertuples()];q=science.fuse(g,np.diag(np.array(sig)**2),r.los_m,A,r.sigma_m);st.json(q);return
        if k==10:
            mode=st.radio('Source',['Synthetic training stack','Uploaded geocoded MintPy stack'])
            if mode=='Synthetic training stack':d,a,event=science.demo();st.warning('SYNTHETIC field with deliberate injected displacement patch.')
            else:
                from live_engine.eqsat_v10d.ingest import mintpy
                f=st.file_uploader('Geocoded MintPy HDF5',type=['h5','hdf5']);src=st.text_input('Source / reference metadata')
                if f is None or not src or not st.checkbox('I verified same grid, units, spatial/temporal reference, quality and standard sign.'):return
                if f.size>80_000_000:raise ValueError('Upload exceeds limit')
                cube=mintpy(io.BytesIO(f.getvalue()),'USER SUPPLIED (unverified): '+src);d,a=cube.dates,cube.values;event=d[len(d)//2]
            event=str(st.date_input('Review split date',value=pd.to_datetime(event).date()));th=st.number_input('Minimum absolute median contrast (mm)',.1,1000.,10.);ratio=st.number_input('Minimum robust ratio',.1,30.,3.);floor=st.number_input('Baseline noise floor (mm)',.1,100.,2.)
            delta,score,flag,q=science.screen(d,a,event,th/1000,ratio,floor/1000);plot_screen(delta,score,flag);st.json(q);return
        d=load()
        if d is None:return
        if k in (0,1):
            reg=choose(d);ss=['sentinel1_slc'] if k==0 else [x for x in c.SOURCES if x.startswith('nisar')]
            pp=packets(d,reg['id'],ss);table(pp);product_table(pp);region_map(reg,pp)
            if k==1:st.subheader('NASA CMR collection editions');st.caption(d['editions']['status']+' | '+str(d['editions']['retrieved_utc']));st.dataframe(pd.DataFrame(d['editions']['rows']))
            return
        if k==2:
            st.link_button('COMET LiCSAR Portal','https://comet.nerc.ac.uk/comet-lics-portal/');reg=choose(d);f=frame_packet();rs=[r for r in f['rows'] if r['region_id']==reg['id']]
            st.caption(f"{f['status']} | Retrieved {f['retrieved_utc']} | Public frame metadata; portal counts may lag.")
            st.dataframe(pd.DataFrame([{k:v for k,v in x.items() if k!='geometry'} for x in rs]));region_map(reg,[],rs)
            u=st.file_uploader('Optional analyst-provided frame GeoJSON',type='geojson')
            if u:
                if u.size>8_000_000:raise ValueError('Frame file too large')
                src=st.text_input('Source of frame footprints')
                if src:st.dataframe(pd.DataFrame(queue.frame_select(json.loads(u.getvalue()),reg['box'],src)))
            return
        if k==3:
            st.info('No tokens or product files are accepted on the public Streamlit server. Use local CLI with private Earthdata credentials.')
            ids=sorted({r['id'] for p in d['packets'] for r in p['rows'] if r['url']})
            chosen=st.multiselect('Select up to ten public catalogue product identifiers',ids,max_selections=10)
            cap=st.number_input('Total download cap (GB)',.1,20.,2.)
            if chosen:
                q=downloads.plan(d,chosen);st.dataframe(pd.DataFrame(q));cmd='python scripts/download_eqsat_v10e.py '+' '.join('--id '+shlex.quote(x) for x in chosen)+' --max-bytes '+str(int(cap*1e9));st.code(cmd);st.caption('DRY RUN by default; review plan and run locally with --execute only when authorized.')
            st.link_button('NASA Earthdata Login','https://urs.earthdata.nasa.gov/');return
        if k==4:
            st.write('Scheduled metadata refresh: 01:17, 07:17, 13:17, 19:17 UTC. 06:47, 12:47, 18:47, 00:47 IST.')
            st.code('python scripts/update_eqsat_v10e.py\npython scripts/publish_eqsat_v10e.py\npython scripts/update_eqsat_v10e_frames.py')
            st.info('Run GitHub Actions on main. No large imagery downloads, future overpass predictions or raw processing are scheduled. Provider latency varies.')
            table(d['packets']);return
        if k==5:
            reg=choose(d);cut=st.slider('Minimum planar footprint overlap proxy',.1,1.,.5,.05);days=st.number_input('Maximum temporal baseline days',1,180,48)
            if not reg.get('event') and st.checkbox('Filter candidates by a user-supplied event anchor'):
                st.caption('Enter a reviewed catalogue event. This tests temporal bracketing and footprint coverage, not earthquake attribution.')
                anchor=st.text_input('Event ID / provider reference')
                time=st.text_input('Event UTC ISO timestamp',value='')
                w,s,e,n=reg['box'];lon=st.number_input('Event longitude',w,e,(w+e)/2);lat=st.number_input('Event latitude',s,n,(s+n)/2)
                if not anchor or not time:return
                c.date(time);reg={**reg,'event':{'id':anchor,'time_utc':time,'lon':lon,'lat':lat}}
                rmap={x['id']:x for p in packets(d,reg['id']) for x in p['rows']}
                jobs=queue.matches(list(rmap.values()),reg,cut,days)
            else:jobs=[r for r in queue.build(d,cut,days)['rows'] if r['region_id']==reg['id']]
            st.metric('Candidates for review',len(jobs));st.dataframe(pd.DataFrame(jobs));st.download_button('Download review queue JSON',json.dumps(jobs,indent=2),'review_queue.json');st.caption('No detected deformation. Same path, beam, direction and polarization; actual burst and orbit compatibility must be verified.');return
        if k in (6,7):
            reg=choose(d,['karnataka'] if k==6 else [x for x in c.REGIONS if x.startswith('himalaya')]);pp=packets(d,reg['id']);table(pp);region_map(reg,pp);product_table(pp);return
        if k==8:
            p=DATA/'latest/event_archive.json';q=json.loads(p.read_text()) if p.exists() else queue.event_archive(d,queue.build(d));st.info(q['warning']);st.dataframe(pd.DataFrame(q['events']));st.download_button('Download selected event archive',json.dumps(q,indent=2),'event_archive.json');return
        if k==11:
            f=frame_packet();jobs=queue.build(d)['rows'];st.metric('Provider catalogue records (window hits)',sum(len(p['rows']) for p in d['packets']));st.metric('Review queue candidates',len(jobs));st.metric('LiCSAR regional frame matches',len(f['rows']));table(d['packets']);st.write('USGS',d['events']['status'],d['events']['retrieved_utc']);st.write('CMR',d['editions']['status'],d['editions']['retrieved_utc']);st.write('COMET',f['status'],f['retrieved_utc']);st.download_button('Google Earth metadata footprints',kml.footprints(d),'satellite_footprints.kml');st.download_button('Google Earth reported events',kml.events(d),'selected_events.kml');st.info('Authenticated product retrieval and actual deformation data remain external to this catalogue dashboard.');return
    except (ValueError,KeyError,OSError,TypeError,IndexError,RuntimeError) as e:st.error(str(e))

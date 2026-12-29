"""Streamlit regional weather UI; CPU maps and dependency-free HTML Canvas."""
import json,math
from datetime import datetime,timezone,timedelta
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import streamlit as st
import streamlit.components.v1 as components
from . import providers as p,analysis as a
TITLES={584:'Indian Ocean Wind Circulation',585:'Indian Ocean Surface Current Animation',586:'Indian Ocean Wave and Swell Monitoring',587:'Indian Ocean Rainfall Monitoring',588:'Arabian Sea Wind Circulation',589:'Arabian Sea Cyclone Monitoring',590:'Arabian Sea Wave Forecasting',591:'Bay of Bengal Wind Circulation',592:'Bay of Bengal Cyclone Monitoring',593:'Bay of Bengal Rainfall and Storm Monitoring',594:'Southwest and Northeast Monsoon Circulation',595:'Integrated Indian Ocean Forecasting Dashboard'}
LABEL={'speed':('Vector speed (m/s)','viridis',0,25),'current':('Merged ocean current (m/s)','viridis',0,1.5),'hs':('Combined significant wave height (m)','turbo',0,10),'swell':('First swell partition height (m)','turbo',0,8),'period':('Primary wave mean period (s)','plasma',0,20),'rain':('Accumulated precipitation (mm water equivalent)','YlGnBu',0,120),'mslp':('Mean sea-level pressure (hPa)','viridis',980,1030)}
@st.cache_data(show_spinner=False)
def coast():
    d=json.loads((p.ARCH/'coastlines.geojson').read_text());lines=[]
    for f in d['features']:
        g=f['geometry'];lines.extend([g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else [])
    return lines
def load(k):
    try:return p.load(k)
    except FileNotFoundError:st.error('Missing '+k+' snapshot. Upload data/coastal_v10r/archive.');st.stop()
def provenance(o,mode):
    st.caption(f"{mode} · source coverage/reference {o['valid_through']} · {o['definition']}")
    with st.expander('Source provenance & checksums'):
        st.write(o['citation'])
        for k,v in o['sources'].items():st.write(k+' — '+v['url']);st.caption('SHA-256 '+v['sha256']+' · processed '+v['retrieved_utc'])
def base_map(ax,region):
    w,e,s,n=p.REGIONS[region];ax.set_facecolor('#e8f0f6');ax.set(xlim=(w,e),ylim=(s,n),xlabel='Longitude (°E)',ylabel='Latitude (°N)')
    for q in coast():
        q=np.asarray(q);ax.plot(q[:,0],q[:,1],color='#738995',lw=.55,zorder=4)
    ax.grid(alpha=.15)
def make_map(y,x,v,field,region,title,uv=None):
    fig,ax=plt.subplots(figsize=(10,5.8),layout='constrained');base_map(ax,region);label,cmap,lo,hi=LABEL[field]
    z=ax.pcolormesh(x,y,np.ma.masked_invalid(v),cmap=cmap,vmin=lo,vmax=hi,shading='nearest',rasterized=True);fig.colorbar(z,ax=ax,label=label,shrink=.85,extend='max')
    if uv:
        u,w=uv;step=max(1,int(max(v.shape)/28));xx,yy=np.meshgrid(x[::step],y[::step]);uu=u[::step,::step];vv=w[::step,::step]
        ax.quiver(xx,yy,uu,vv,color='#21333a',alpha=.9,scale=(24 if field=='current' else 240),width=.0022,zorder=5)
    ax.set_title(title);return fig
def show(fig):
    st.pyplot(fig,clear_figure=True);plt.close(fig)
def download_csv(y,x,f,name):
    d=a.frame_csv(y,x,f);st.download_button('Download displayed sample CSV',d.to_csv(index=False).encode(),name+'.csv','text/csv',key='csv_'+name)
def layer(name):
    path=p.ROOT/'google_earth/coastal_v10r'/name
    if path.is_file():st.download_button('Download '+name,path.read_bytes(),name,'application/vnd.google-earth.kmz',key='kmz_'+name)
def part_html(y,x,u,v,title,iscurrent):
    data={'y':y.tolist(),'x':x.tolist(),'u':p.gridlist(u),'v':p.gridlist(v),'coast':coast(),'title':title,'max':1.5 if iscurrent else 25,'dt':38000 if iscurrent else 2400,'count':460 if iscurrent else 750}
    return (__import__('pathlib').Path(__file__).with_name('particles.html').read_text()).replace('__DATA__',json.dumps(data,allow_nan=False).replace('</','<\\/'))
def lead_select(o,key='lead',initial=0):
    return st.select_slider('Forecast lead from initialization',options=list(p.LEADS),value=initial,format_func=lambda h:f'f{h:03} · {o["frames"][str(h)]["valid"][:16].replace("T"," ")} UTC',key=key)
def metrics(y,v,unit):
    s=a.stats(y,v);cols=st.columns(3);cols[0].metric('Valid grid samples',f'{s["n"]:,}');cols[1].metric('Latitude-weighted mean',f'{s["mean"]:.2f} {unit}');cols[2].metric('Maximum sampled value',f'{s["max"]:.2f} {unit}')
def wind(region,current=False):
    o,m=load('currents' if current else 'atmos');provenance(o,m);tag=region.lower().replace(' ','_')
    if current:
        frame=st.selectbox('Provider valid time (UTC)',sorted(o['frames']));level='10';field='current'
        st.info('Current direction includes modeled wave and tidal drift; cells use nominal 4° sampling and only accept provider sea-grid centers within 0.5°. This is sparse, not a navigation product. API does not specify initialization time.')
    else:
        frame=lead_select(o);level=st.radio('Wind level',['10','850'],format_func=lambda k:'10 m surface wind' if k=='10' else '850 hPa lower troposphere',horizontal=True);field='speed'
    y,x,f=a.vector(o,frame,region,level);u,v=f['u'],f['v'];sp=a.magnitude(u,v)
    metrics(y,sp,'m/s');title=region+' · '+(frame if current else f'f{frame:03} · '+o['frames'][str(frame)]['valid'][:16]+' UTC')
    if st.toggle('Animate particles',value=True):
        components.html(part_html(y,x,u,v,title,current),height=620,scrolling=False)
    show(make_map(y,x,sp,field,region,title,uv=(u,v)))
    st.caption('Atmospheric windows include land and ocean; current samples use an ocean mask. Arrows show direction toward motion. Vectors displayed on a geographic sampling grid; animated particles use a frozen velocity field, visually accelerated and reset when interpolation fails. No time-varying trajectory claim.')
    if current:
        table=a.frame_csv(y,x,{'u_m_s':u,'v_m_s':v,'speed_m_s':sp})
        actual=[o['actual_provider_centers'].get(f'{int(lat)},{int(lon)}',[None,None]) for lat,lon in zip(table.latitude,table.longitude)]
        table[['provider_latitude','provider_longitude']]=np.asarray(actual)
        st.download_button('Download displayed samples with provider coordinates',table.to_csv(index=False).encode(),tag+'_current.csv','text/csv')
        st.caption('Packaged current layer contains the first provider valid time only.');layer('indian_ocean_currents.kmz')
    else:
        download_csv(y,x,{'u_m_s':u,'v_m_s':v,'speed_m_s':sp},tag+'_wind')
        if level=='850':st.caption('Packaged regional wind arrows are at 10 m, not 850 hPa.')
        layer(tag+f'_wind_f{frame:03}.kmz')
def waves(region,forecast=False):
    o,m=load('wave');provenance(o,m);lead=lead_select(o,initial=24 if forecast else 0)
    key=st.radio('Wave field',['hs','swell','period'],format_func=lambda k:LABEL[k][0],horizontal=True)
    y,x,f=a.field(o,lead,region,key);v=f[key];metrics(y,v,'s' if key=='period' else 'm')
    show(make_map(y,x,v,key,region,f'{region} · f{lead:03} · '+o['frames'][str(lead)]['valid'][:16]+' UTC'))
    df=[]
    for h in p.LEADS:
        yy,xx,ff=a.field(o,h,region,key);s=a.stats(yy,ff[key]);df.append({'lead_hour':h,'sample_mean':s['mean'],'sample_max':s['max']})
    st.subheader('Forecast lead comparison');st.line_chart(pd.DataFrame(df).set_index('lead_hour'))
    st.warning('Model output. Significant wave height is not a maximum individual wave height. First swell partition is not total swell. Not for navigation or official coastal warnings.')
    download_csv(y,x,f,region.lower().replace(' ','_')+'_'+key+f'_f{lead:03}')
    if key=='hs':layer(region.lower().replace(' ','_')+f'_wave_f{lead:03}.kmz')
    else:
        if lead!=0:st.caption('Packaged swell/period field is f000; use CSV for selected forecast lead.')
        layer(region.lower().replace(' ','_')+f'_{key}_f000.kmz')
def rainfall(region,storm=False):
    o,m=load('atmos');provenance(o,m)
    interval=st.radio('Accumulation interval',['0–24h','24–48h','0–48h'],horizontal=True)
    y,x,f=a.rain(o,interval,region);metrics(y,f['rain'],'mm')
    show(make_map(y,x,f['rain'],'rain',region,f'{region} · {interval} from '+o['init_utc']))
    st.caption('Water-equivalent total precipitation (rain and other hydrometeors), not satellite measurement or actual station rainfall. 24–48h derived by subtracting f024 from f048; inconsistent negatives masked, small packing differences clipped. No flood or storm warning.')
    download_csv(y,x,f,region.lower().replace(' ','_')+'_rain')
    layer(region.lower().replace(' ','_')+'_precip_'+{'0–24h':'f024','24–48h':'day2','0–48h':'f048'}[interval]+'.kmz')
    if storm:
        lead=lead_select(o,key='storm_pressure');y,x,f=a.field(o,lead,region,'mslp')
        st.subheader('Modeled mean sea-level pressure');show(make_map(y,x,f['mslp'],'mslp',region,f'Mean sea-level pressure · f{lead:03}'))
        st.caption('Low pressure alone does not establish a tropical cyclone; consult official advisories.')
        st.link_button('IMD RSMC New Delhi — official cyclone bulletins','https://rsmcnewdelhi.imd.gov.in/')
def cyclone(region):
    o,m=load('cyclones');provenance(o,m)
    maxyear=max(r[1] for r in o['rows']);dates=st.slider('Archived cyclone seasons',1980,maxyear,(max(1980,maxyear-4),maxyear))
    df=a.tracks(o,region,*dates);st.metric('Distinct storm IDs intersecting sampled window',int(df.sid.nunique()));st.metric('Track records inside window',len(df))
    if df.empty:st.info('No archive points within selected years/window.');return
    opts=['All tracks']+list(df.drop_duplicates('sid').apply(lambda r:f'{r.sid} | {r["name"]} | {r.season}',axis=1))
    choice=st.selectbox('Storm track',opts);d=df if choice=='All tracks' else df[df.sid==choice.split(' | ')[0]]
    fig,ax=plt.subplots(figsize=(10,6),layout='constrained');base_map(ax,region)
    for sid,g in d.groupby('sid'):
        # Split gaps > 12 h to avoid connecting disjoint sections through land/other basins.
        g=g.sort_values('utc');parts=(pd.to_datetime(g.utc).diff().dt.total_seconds().fillna(0)>43200).cumsum()
        for _,part in g.groupby(parts):ax.plot(part.longitude,part.latitude,color='#bf4e56' if 'PROVISIONAL' in part.track_type.values else '#196a96',lw=1,alpha=.78)
        ax.scatter(g.longitude,g.latitude,s=8,color='#2b839d',alpha=.6)
    ax.set_title(f'{region} IBTrACS archive · {dates[0]}–{dates[1]}');show(fig)
    st.caption('Provisional segments red; archive segments blue. Archive point counts are not official cyclone-frequency statistics. Different agencies may use different wind averaging periods; columns retained separately.')
    st.dataframe(d.tail(200),hide_index=True);st.download_button('Download selected track CSV',d.to_csv(index=False).encode(),region.lower().replace(' ','_')+'_ibtracs.csv','text/csv')
    layer(region.lower().replace(' ','_')+'_cyclones.kmz')
    st.warning('IBTrACS is a dated archive and not an active cyclone warning feed. For current bulletins and warnings use the official authority.')
    st.link_button('IMD RSMC New Delhi — official cyclone bulletins','https://rsmcnewdelhi.imd.gov.in/')
    at,mode=load('atmos');st.subheader('Independent GFS model pressure context');provenance(at,mode);y,x,ff=a.field(at,0,region,'mslp');show(make_map(y,x,ff['mslp'],'mslp',region,'GFS f000 pressure · '+at['init_utc']))
def monsoon():
    o,m=load('monsoon');provenance(o,m);season=st.radio('Climatological season',['Southwest (JJAS)','Northeast (OND)'],horizontal=True)
    y,x,f=a.seasonal(o,season);sp=a.magnitude(f['u'],f['v']);metrics(y,sp,'m/s')
    show(make_map(y,x,sp,'speed','Indian monsoon',season+' · 1991–2020 climatology',uv=(f['u'],f['v'])))
    if st.toggle('Animate climatological winds',value=True):components.html(part_html(y,x,f['u'],f['v'],season+' · 850 hPa climatology',False),height=620)
    st.caption('Arithmetic mean of monthly mean east/north wind components over the selected calendar months. Not a live onset/withdrawal declaration, and not daily or station observations. High-elevation pressure levels can be below terrain.')
    download_csv(y,x,{'u_m_s':f['u'],'v_m_s':f['v'],'speed_m_s':sp},'monsoon_'+season.split()[0].lower())
    layer('monsoon_southwest.kmz' if season.startswith('Southwest') else 'monsoon_northeast.kmz')
    at,mode=load('atmos');st.subheader('Current bundled GFS 850 hPa reference');provenance(at,mode);y,x,f=a.vector(at,0,'Indian monsoon','850')
    show(make_map(y,x,a.magnitude(f['u'],f['v']),'speed','Indian monsoon','GFS f000 · '+at['init_utc'],uv=(f['u'],f['v'])))
def integrated():
    at,am=load('atmos');wa,wm=load('wave');cu,cm=load('currents');cy,cym=load('cyclones')
    region=st.selectbox('Regional window',['Indian Ocean','Arabian Sea','Bay of Bengal']);lead=lead_select(at,initial=24)
    st.caption('Separate source clocks; compare only matching valid times. Forecast leads are relative to each model cycle.')
    st.info(f'Atmosphere init: {at["init_utc"]} | wave init: {wa["init_utc"]} | current first valid: {sorted(cu["frames"])[0]} | best-track latest: {cy["valid_through"]}')
    if at['init_utc']!=wa['init_utc']:st.warning('Model cycles differ; wave and atmospheric panels are not synchronized.')
    t1,t2,t3=st.tabs(['Wind & pressure','Wave & rainfall','Current & cyclone archive'])
    with t1:
        y,x,f=a.vector(at,lead,region);show(make_map(y,x,a.magnitude(f['u'],f['v']),'speed',region,'GFS wind · '+at['frames'][str(lead)]['valid'],uv=(f['u'],f['v'])))
        y,x,f=a.field(at,lead,region,'mslp');show(make_map(y,x,f['mslp'],'mslp',region,'GFS pressure · '+at['frames'][str(lead)]['valid']));provenance(at,am)
    with t2:
        y,x,f=a.field(wa,lead,region,'hs');show(make_map(y,x,f['hs'],'hs',region,'GFSwave · '+wa['frames'][str(lead)]['valid']))
        interval='0–48h' if lead==48 else '0–24h';y,x,f=a.rain(at,interval,region);show(make_map(y,x,f['rain'],'rain',region,'GFS precipitation '+interval));provenance(wa,wm)
    with t3:
        # independent ocean-current clock; never imply synoptic alignment
        ts=sorted(cu['frames'])[0];y,x,f=a.vector(cu,ts,region)
        if np.isfinite(f['u']).any():show(make_map(y,x,a.magnitude(f['u'],f['v']),'current',region,'SMOC current · '+ts,uv=(f['u'],f['v'])))
        else:st.info('No valid current grid samples in region')
        provenance(cu,cm);d=a.tracks(cy,region,2024,2100);st.metric('Archive storm IDs since 2024',d.sid.nunique());st.dataframe(d.tail(10),hide_index=True);provenance(cy,cym)
    with st.expander('Refresh status'):
        f=p.DATA/'refresh_status.json'
        st.json(json.loads(f.read_text()) if f.exists() else {'status':'Bundled archive; workflow not yet run in your repository'})
    st.warning('Research and educational regional forecast viewer; no operational forecasts or warnings produced. Model forecasts may be stale; always check issuance and valid dates.')
def page(n):
    st.title(TITLES[n]);st.caption(f'COASTAL-V1.0R · CH{n-400:03} · regional scientific model explorer')
    if n in (584,588,591):wind({584:'Indian Ocean',588:'Arabian Sea',591:'Bay of Bengal'}[n])
    elif n==585:wind('Indian Ocean',True)
    elif n in (586,590):waves('Indian Ocean' if n==586 else 'Arabian Sea',n==590)
    elif n in (587,593):rainfall('Indian Ocean' if n==587 else 'Bay of Bengal',n==593)
    elif n in (589,592):cyclone('Arabian Sea' if n==589 else 'Bay of Bengal')
    elif n==594:monsoon()
    elif n==595:integrated()

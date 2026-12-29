"""Streamlit Q pages, CPU-rendered geographic figures without WebGL."""
import json,math
from datetime import date
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import streamlit as st
from . import providers as p,analysis as a
TITLES={569:'Global Snow Cover Monitoring',570:'Snow Water Equivalent Monitoring',571:'Global Permafrost Monitoring',572:'Himalayan Glacier Monitoring',573:'Karakoram Glacier Monitoring',574:'Tibetan Plateau Cryosphere',575:'Glacial Lake Monitoring',576:'Glacial Lake Outburst Flood Screening',577:'Snowmelt and River Runoff Analysis',578:'Himalayan Glacier Mass Balance',579:'Indian Himalayan Cryosphere Dashboard',580:'Integrated Mountain Cryosphere Digital Twin',581:'Indian Ocean Climate Dashboard',582:'Bay of Bengal Climate Dashboard',583:'Arabian Sea Climate Dashboard'}
@st.cache_data(show_spinner=False)
def coast():
    q=json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())
    return [np.asarray(f['geometry']['coordinates'],float) for f in q['features'] if f['geometry']['type']=='LineString']
def load(k):
    try:return p.load(k)
    except FileNotFoundError:st.error('Missing scientific snapshot '+k+'; upload data/coastal_v10q/archive.');st.stop()
def provenance(o,mode):
    st.caption(f"{mode} · provider coverage {o['valid_through']} · {o['definition']}")
    with st.expander('Source and scientific provenance'):
        st.write(o['citation'])
        for k,v in o['sources'].items():st.write(k+' — '+v['url']);st.caption('SHA-256: '+v['sha256']+' · processed '+v['retrieved_utc'])
def mapfig(d,key,window,title,points=False):
    w,e,s,n=window;label,cmap,lo,hi=a.FIELDS[key]
    fig,ax=plt.subplots(figsize=(10,5.5),layout='constrained');ax.set_facecolor('#e7eff6')
    for q in coast():ax.plot(q[:,0],q[:,1],color='#7b8b99',lw=.45,zorder=1)
    valid=d[np.isfinite(d[key])];marker='o' if points else 's'
    sc=ax.scatter(valid.longitude,valid.latitude,c=valid[key],s=9 if points else (6 if e-w>150 else 12),marker=marker,cmap=cmap,vmin=lo,vmax=hi,linewidths=0,zorder=2)
    fig.colorbar(sc,ax=ax,label=label,shrink=.82,extend='both');ax.set(xlim=(w,e),ylim=(s,n),xlabel='Longitude (°E)',ylabel='Latitude (°N)',title=title)
    ax.grid(alpha=.15);return fig
def show(f):
    st.pyplot(f,clear_figure=True);plt.close(f)
def csv(d,k):
    st.download_button('Download displayed CSV',d.to_csv(index=False).encode(),k+'.csv','text/csv',key='csv_'+k)
def layer(name):
    path=p.ROOT/'google_earth/coastal_v10q'/name
    if path.is_file():st.download_button('Download latest packaged Google Earth layer',path.read_bytes(),name,'application/vnd.google-earth.kmz',key='kmz_'+name)
def oceans(region):
    dates=p.ocean_dates()
    if not dates:st.error('Missing ocean archive');st.stop()
    day=st.selectbox('Provider analysis date (UTC)',dates,index=len(dates)-1)
    o,mode=load(p.daykey(day));provenance(o,mode)
    st.caption(f"OISST {o['status']} · sample spacing {o['regions'][region]['spacing']}° · rectangle {p.OCEANS[region]}; not official basin boundaries.")
    field=st.radio('Ocean field',list(('sst','anomaly','category','duration','uncertainty')),format_func=lambda k:a.FIELDS[k][0],horizontal=True)
    d=a.ocean_frame(o,region,field);ts=a.ocean_frame(o,region,'sst');an=a.ocean_frame(o,region,'anomaly');cat=a.ocean_frame(o,region,'category')
    c1,c2,c3=st.columns(3);c1.metric('Sampled mean SST',f'{a.weighted(ts,"sst"):.2f} °C');c2.metric('Sampled mean anomaly',f'{a.weighted(an,"anomaly"):+.2f} °C');c3.metric('Sampled CRW category ≥1',f'{100*a.weighted(cat.assign(flag=(cat.category>=1).astype(float)),"flag"):.1f}%')
    if field=='category':st.caption('CRW daily category 0 = no thermal exceedance; 1 moderate, 2 strong, 3 severe, 4 extreme, 5 beyond extreme. Daily thermal intensity is not an event-duration test.')
    elif field in ('duration','uncertainty'):st.caption('CRW standard ongoing event duration allows gaps up to two days; uncertainty period is the provider field, not measurement error in temperature.')
    st.caption('Weighted means refer to valid sampled locations only; not exact basin-integrated means. Missing values remain missing.')
    show(mapfig(d,field,p.OCEANS[region],f'{region} · {day}'))
    trend=a.ocean_trend(region,field);st.subheader('Available daily comparison');st.caption('Category trend = latitude-weighted sample percentage with daily category ≥1; other fields = weighted sample means.');st.line_chart(trend[['value']]);csv(d,region.lower().replace(' ','_')+'_'+field)
    layer(region.lower().replace(' ','_')+'_'+field+'.kmz')
def snow(presence):
    dates=p.gfs_dates();mode=st.radio('Dataset',['Daily GFS analysis','Historical NCEP R2 archive'],horizontal=True)
    field='presence' if presence else 'swe'
    threshold=st.number_input('Snow presence SWE threshold (mm)',min_value=.1,max_value=50.,value=1.) if presence else 1.
    if mode.startswith('Daily'):
        if not dates:st.error('Missing GFS data');st.stop()
        day=st.selectbox('GFS date (00 UTC)',dates,index=len(dates)-1);o,m=load(p.gfs_key(day));provenance(o,m)
        if not presence:field=st.radio('Snow field',['swe','depth'],format_func=lambda k:a.FIELDS[k][0],horizontal=True)
        grid=a.gfs_grid(o,field,threshold)
    else:
        o,m=load('snow');provenance(o,m);day=st.selectbox('Last 6-hour analysis by month',o['dates'],index=len(o['dates'])-1)
        grid=a.old_snow_grid(o,o['dates'].index(day),field,threshold)
    region=st.selectbox('Map region',['Global',*p.MOUNTAINS]);window=(-180,180,-90,90) if region=='Global' else p.MOUNTAINS[region]
    d=a.subset(a.points(grid,field),window)
    st.metric('Valid model samples',len(d));st.metric('Latitude-weighted sample mean',f'{a.weighted(d,field)*(100 if presence else 1):.2f}'+(' % above threshold' if presence else (' mm' if field=='swe' else ' m')))
    st.warning('No satellite snow-cover fraction: thresholded SWE is a model snow-presence proxy. Sample statistics include zero-valued ocean cells where the provider reports them; not land snow extent.')
    show(mapfig(d,field,window,day));csv(d,'snow_'+field)
    layer('gfs_'+field+'.kmz')
def permafrost():
    o,m=load('permafrost');provenance(o,m);labels=['Historical mean','+2°C stabilized warming mean']
    choice=st.radio('Model scenario',[*labels,'Scenario minus historical'],horizontal=True)
    v=np.asarray(o['fields'][labels[1]],float)-np.asarray(o['fields'][labels[0]],float) if choice=='Scenario minus historical' else o['fields'][choice]
    field='difference' if choice=='Scenario minus historical' else 'permafrost';d=a.points(dict(lat=o['lat'],lon=o['lon'],fields={field:v}),field)
    region=st.selectbox('Geographic window',['Global',*p.MOUNTAINS]);window=(-180,180,-90,90) if region=='Global' else p.MOUNTAINS[region];d=a.subset(d,window)
    st.warning('Historical model and equilibrium warming sensitivity; not real-time ground temperature or a forecast for a calendar year.');show(mapfig(d,field,window,choice));csv(d,'permafrost');layer('permafrost_historical.kmz');layer('permafrost_warming.kmz')
def glaciers(region,trend_only=False):
    o,m=load('glaciers');provenance(o,m);year=st.select_slider('Hydrological end year',o['years'],value=o['years'][-1])
    d=a.glacier_points(o,year,region);tr=a.glacier_trend(o,region)
    if d.empty:st.info('No grid cells for this selection');return
    c1,c2=st.columns(2);c1.metric('Grid-cell mass change sum',f"{d['gt'].sum():+.3f} Gt");c2.metric('Area-weighted mass change',f'{np.average(d.mwe,weights=d.area_km2):+.3f} m w.e.')
    st.caption('Region is a geographic rectangle, not a political boundary or official glacier inventory region. Annual estimates, not current mass or glacier flow. Provider per-cell uncertainty stays in CSV; no aggregate confidence interval is inferred.')
    if not trend_only:show(mapfig(d,'mwe',p.MOUNTAINS[region],f'{region} · {year}'))
    st.subheader('Annual mass-change history');st.line_chart(tr[['mass_change_gt']]);st.line_chart(tr[['area_weighted_mwe']]);csv(d,'glacier_cells');csv(tr.reset_index(),'glacier_history')
    layer('glaciers_'+{'Himalayan window':'himalaya','Karakoram window':'karakoram','Tibetan Plateau window':'tibet','Indian Himalayan geographic window':'indian_himalaya','High Mountain Asia window':'hma'}[region]+'.kmz')
def lakes(screen=False):
    region=st.selectbox('Geographic window',list(p.MOUNTAINS),index=4)
    if not screen:
        o,m=load('lakes');provenance(o,m);area=st.slider('Minimum lake area (km²)',0.,1.,.05,step=.05);el=st.slider('Minimum elevation (m)',0,7000,3000,step=100)
        d=a.lake_filter(o,region,area,el);st.metric('Inventory lakes in selected window',len(d));st.metric('Sum of inventory lake areas',f'{d.area_km2.sum():.2f} km²')
        show(mapfig(d,'area_km2',p.MOUNTAINS[region],'Filtered historical lake inventory',True));csv(d,'lakes');layer('glacial_lakes.kmz')
    else:
        st.warning('Research screening only. Expansion does not establish breach probability, trigger, dam stability, flood pathway or warning. Use authorized hazard assessments for emergencies.')
        o,m=load('glo');provenance(o,m);d=a.glo_frame(o,region)
        significant=st.checkbox('Only provider-flagged significant positive expansion',value=False)
        if significant:d=d[d.significant.astype(str).str.upper().eq('TRUE')&(d.expansion_km2_y>0)]
        st.metric('GLO lakes selected',len(d));show(mapfig(d,'expansion_km2_y',p.MOUNTAINS[region],'Lake expansion rate; no hazard classification',True));csv(d,'glo_screening')
        if not d.empty:
            id=st.selectbox('Lake ID',sorted(d.lake_id.unique()));keep=st.checkbox('Include provider-flagged temporal outliers')
            t=a.glo_series(o,id,keep)
            if not t.empty:st.line_chart(t.set_index('year')[['area_km2']]);st.dataframe(t,hide_index=True);csv(t,'glo_area_history')
        layer('glo_expansion.kmz')
def runoff():
    ds=p.gfs_dates()
    if len(ds)<2:st.error('At least two GFS snapshots required');st.stop()
    start=st.selectbox('Earlier analysis',ds[:-1],index=len(ds)-2);end=st.selectbox('Later analysis',[d for d in ds if d>start],index=len([d for d in ds if d>start])-1)
    o1,m1=load(p.gfs_key(start));o2,m2=load(p.gfs_key(end));provenance(o1,m1);provenance(o2,m2)
    r=st.selectbox('Mountain window',list(p.MOUNTAINS));d=a.subset(a.points(a.snow_decline(o1,o2),'decline'),p.MOUNTAINS[r]);show(mapfig(d,'decline',p.MOUNTAINS[r],f'{start} → {end}'))
    st.warning('Positive SWE decline is not measured snowmelt: settling, sublimation, redistribution, model analysis changes and snowfall can affect it. No river observations or routed flood forecast.')
    sample=max(0.,float(a.weighted(d,'decline')));st.metric('Sampled mean positive SWE decline',f'{sample:.2f} mm')
    st.subheader('User-defined hypothetical uniform catchment')
    area=st.number_input('Catchment area (km²)',min_value=.01,value=100.);loss=st.number_input('Assumed SWE water release (mm)',min_value=0.,value=float(round(sample,3)));factor=st.slider('Assumed runoff fraction',0.,1.,.5)
    volume,flow=a.runoff_scenario(loss,area,factor,(date.fromisoformat(end)-date.fromisoformat(start)).days)
    c1,c2=st.columns(2);c1.metric('Scenario runoff volume',f'{volume:,.0f} m³');c2.metric('Scenario mean discharge',f'{flow:,.2f} m³/s')
    st.caption('Assumes uniform water input across the user-specified area and constant interval-mean discharge; no routing, losses beyond selected fraction, or calibrated basin hydrology.');csv(d,'swe_decline');layer('gfs_swe_decline.kmz')
def integrated(india=False):
    region='Indian Himalayan geographic window' if india else st.selectbox('Mountain geographic window',list(p.MOUNTAINS),index=4)
    g,gm=load('glaciers');l,lm=load('lakes');ds=p.gfs_dates();s,sm=load(p.gfs_key(ds[-1]))
    gy=g['years'][-1];gl=a.glacier_points(g,gy,region);lk=a.lake_filter(l,region,0.,0.);snow=a.subset(a.points(s,'swe'),p.MOUNTAINS[region])
    c1,c2,c3=st.columns(3);c1.metric(f'Mass change ({gy})',f"{gl['gt'].sum():+.2f} Gt");c2.metric('Lakes (2022–24 inventory)',len(lk));c3.metric('GFS sampled SWE',f'{a.weighted(snow,"swe"):.2f} mm')
    st.caption('Independent dates and datasets: not a simultaneous measurement or causal model. No administrative boundaries implied.')
    t1,t2,t3=st.tabs(['Glacier mass','Lakes','Snow'])
    with t1:provenance(g,gm);show(mapfig(gl,'mwe',p.MOUNTAINS[region],f'WGMS · {gy}'));st.line_chart(a.glacier_trend(g,region)[['mass_change_gt']])
    with t2:provenance(l,lm);show(mapfig(lk,'area_km2',p.MOUNTAINS[region],'Inventory lakes',True))
    with t3:provenance(s,sm);show(mapfig(snow,'swe',p.MOUNTAINS[region],s['valid_through']))
    if not india:
        st.subheader('Indian Ocean connection: independent regional surface temperature')
        o,om=load(p.daykey(p.ocean_dates()[-1]));provenance(o,om);d=a.ocean_frame(o,'Indian Ocean','sst');show(mapfig(d,'sst',p.OCEANS['Indian Ocean'],o['valid_through']))
    layer('glaciers_indian_himalaya.kmz' if india else 'glaciers_hma.kmz')
    with st.expander('Data refresh status'):
        for k in ['snow','permafrost','glaciers','lakes','glo']:
            obj,mode=load(k);st.write(k,mode,obj['valid_through'])
        st.write('GFS dates',p.gfs_dates());st.write('Ocean dates',p.ocean_dates())
        f=p.DATA/'refresh_status.json'
        if f.exists():st.json(json.loads(f.read_text()))
def page(number):
    st.title(TITLES[number]);st.caption(f'COASTAL-V1.0Q · CH{number-400:03d} · scientific research / educational application')
    if number==569:snow(True)
    elif number==570:snow(False)
    elif number==571:permafrost()
    elif number in (572,573,574,578):glaciers({572:'Himalayan window',573:'Karakoram window',574:'Tibetan Plateau window',578:'Himalayan window'}[number],number==578)
    elif number in (575,576):lakes(number==576)
    elif number==577:runoff()
    elif number in (579,580):integrated(number==579)
    elif number in (581,582,583):oceans({581:'Indian Ocean',582:'Bay of Bengal',583:'Arabian Sea'}[number])

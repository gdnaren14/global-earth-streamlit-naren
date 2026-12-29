"""Interactive CPU-rendered research dashboards (no WebGL)."""
import json,io
from collections import Counter
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from . import providers as p,analysis as a,exports as e
@st.cache_data(ttl=300,show_spinner=False)
def load(n):return p.load(n)
@st.cache_data(show_spinner=False)
def coastline():return json.loads((p.DATA/'archive/natural_earth_coastlines.geojson').read_text())['features']
def get(n):
    o,where=load(n);st.caption(f"{o.get('kind','Data status')} • {where} • coverage: {o.get('valid_through','see metadata')}")
    with st.expander('Data provenance',expanded=False):st.json(o.get('sources',[]))
    return o
def show(fig):
    st.pyplot(fig,use_container_width=True);plt.close(fig)
def mapbase(box,title):
    fig,ax=plt.subplots(figsize=(10,5.4),layout='constrained');ax.set_facecolor('#eaf4f8')
    for f in coastline():
        g=f['geometry'];ls=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for line in ls:
            v=np.array(line)
            if v[:,0].max()<box[0] or v[:,0].min()>box[1] or v[:,1].max()<box[2] or v[:,1].min()>box[3]:continue
            for s in np.split(v,np.where(abs(np.diff(v[:,0]))>180)[0]+1):
                if len(s)>1:ax.plot(s[:,0],s[:,1],c='#8495a1',lw=.45,zorder=1)
    ax.set(xlim=box[:2],ylim=box[2:],xlabel='Longitude (°)',ylabel='Latitude (°)',title=title,aspect='equal');ax.grid(alpha=.17)
    return fig,ax
def mapped(data,title,box=(-180,180,-80,82),field=None,label='',cmap='viridis',size=25):
    fig,ax=mapbase(box,title)
    if not data.empty:
        sc=ax.scatter(data.lon,data.lat,c=data[field] if field else '#197a91',cmap=cmap if field else None,s=size,zorder=2,linewidths=0)
        if field:fig.colorbar(sc,ax=ax,label=label,shrink=.8)
    show(fig)
def downloads(d,key,desc,field=None,unit=''):
    if d.empty:return
    st.download_button('Download CSV',d.to_csv(index=False).encode(),key+'.csv','text/csv',key=key+'csv')
    if {'lat','lon'}.issubset(d.columns):
        st.download_button('Download Google Earth KMZ',e.kmz(key,desc,d.to_dict('records'),field,unit),key+'.kmz','application/vnd.google-earth.kmz',key=key+'kmz')
from datetime import datetime,timezone
from matplotlib.colors import ListedColormap,BoundaryNorm,LogNorm
TITLES={485:'Global Mangrove Monitoring',486:'Indian Mangrove Distribution',487:'Karnataka Mangrove Monitoring',488:'Global Coral Reef Monitoring',489:'Coral Bleaching Analysis',490:'Ocean Chlorophyll Concentration',491:'Coastal Turbidity Monitoring',492:'Suspended Sediment Visualization',493:'Marine Water Quality Monitoring',494:'Harmful Algal Bloom Monitoring',495:'Coastal Habitat Change Detection',496:'Integrated Coastal Ecosystem Digital Twin'}
def present(n):return any((d/(n+'.json')).is_file() for d in (p.ARCH,p.DATA/'latest'))
def gmw():
    o=get('gmw_history');d=a.frame(o);d0=d[d.code!='GLOBAL'];st.caption('GMW v3 contains 11 mapped epochs, not a continuous annual series. Source confidence bounds are preserved, including records whose interval does not contain the estimate.')
    choices=d[['code','name']].drop_duplicates().set_index('code').name.to_dict();code=st.selectbox('Country or geographic reporting area',list(choices),index=list(choices).index('GLOBAL'),format_func=choices.get)
    q=d[d.code==code].sort_values('year')
    fig,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(q.year,q.area_km2,'o-',color='#157c72');ax.fill_between(q.year,q.ci_low_km2,q.ci_high_km2,color='#a5d0bd',alpha=.4,label='Provider confidence bounds');ax.legend();ax.set(title=choices[code]+' – Global Mangrove Watch v3.0',xlabel='Mapped epoch',ylabel='Mapped extent estimate (km²)');ax.grid(alpha=.2);show(fig)
    st.metric('2020 estimated extent (km²)',f'{q.iloc[-1].area_km2:,.2f}');st.metric('1996–2020 net mapped change (km²)',f'{q.iloc[-1].area_km2-q.iloc[0].area_km2:+,.2f}')
    if (~q.ci_contains_estimate).any():st.warning('One or more published intervals do not contain the estimate. Original values retained; consult provider methodology.')
    st.dataframe(q,hide_index=True);downloads(q,'gmw_v3_history','Historical GMW extent, not current habitat surveys')
    with st.expander('2020 higher-resolution v4.0.19 baseline (different mapping method)',expanded=False):
        v=a.frame(get('gmw_v4'));st.dataframe(v.sort_values('area_km2',ascending=False),hide_index=True);st.caption('Do not subtract v4 2020 from v3 2020 as temporal change. They are separate mapping versions.')
        downloads(v,'gmw_v4_2020','GMW v4 2020 extent')
    t=a.frame(get('gmw_tiles'));mapped(t,'GMW v3 source tile centre locations (coverage, NOT mangrove locations)',size=9);downloads(t,'gmw_tile_coverage','GMW tile footprint centre; not mangrove point location')
def fsi(karnataka=False):
    d=a.fsi_delta(a.frame(get('fsi_karnataka' if karnataka else 'fsi_states')));d=d.sort_values('area_2023_km2')
    st.caption('FSI ISFR 2023 Tables 3.3/3.4: raster assessment, compared to revised 2021 values. Official area totals; these are not direct counts of living trees.')
    c=st.columns(3);c[0].metric('2021 mapped cover (km²)',f'{d.area_2021_km2.sum():,.2f}');c[1].metric('2023 mapped cover (km²)',f'{d.area_2023_km2.sum():,.2f}');c[2].metric('Net reported change',f'{d.change_km2.sum():+.2f} km²')
    fig,ax=plt.subplots(figsize=(10,4.6),layout='constrained');left=np.zeros(len(d))
    for k,label,col in [('very_dense_2023','Very dense','#135f50'),('moderate_2023','Moderately dense','#53a483'),('open_2023','Open','#a5cf94')]:
        ax.barh(d.name,d[k],left=left,label=label,color=col);left+=d[k].to_numpy()
    ax.legend();ax.set(xlabel='2023 area (km²)',title='Canopy-density categories');show(fig);st.dataframe(d,hide_index=True);downloads(d,'fsi_karnataka' if karnataka else 'fsi_india','FSI official mapped cover statistics (not polygons)')
    if karnataka:
        st.subheader('Mangaluru GMW v3 mapped pixels (2020)')
        plot_habitat('2020')
def plot_habitat(selection='2020'):
    ar,m=p.load_pair();state,lat,lon,z=a.gmw_masks(ar,m);step=m['sources'][0]['transform'][0]
    fig,ax=plt.subplots(figsize=(8,6.5),layout='constrained')
    if selection=='difference':
        val=np.ma.masked_where(state==0,state);cm=ListedColormap(['#48af63','#c25d32','#164f76']);norm=BoundaryNorm([.5,1.5,2.5,3.5],3)
        ax.imshow(val,cmap=cm,norm=norm,extent=[lon[0]-step/2,lon[-1]+step/2,lat[-1]-step/2,lat[0]+step/2]);from matplotlib.patches import Patch
        ax.legend(handles=[Patch(color='#48af63',label='2020 only'),Patch(color='#c25d32',label='1996 only'),Patch(color='#164f76',label='Both epochs')],loc='upper right',fontsize=8)
    else:
        v=np.isin(state,[2,3] if selection=='1996' else [1,3]);ax.imshow(np.ma.masked_where(~v,v),cmap=ListedColormap(['#17855f']),extent=[lon[0]-step/2,lon[-1]+step/2,lat[-1]-step/2,lat[0]+step/2]);ax.set_facecolor('#eef4f2')
    ax.set(title=f'Mangaluru GMW v3 • {selection}',xlabel='Longitude (°)',ylabel='Latitude (°)',aspect='equal');show(fig)
    st.caption('Actual GMW source pixels from tile N13E074. Zero/nodata means no mapped class in this raster, not validated absence. ~24 m cells. The crop is not all of Mangaluru or Karnataka.')
    with st.expander('Raster provenance'):st.json(m)
    df=a.mapped_pixels(ar,m,'union' if selection=='difference' else selection)
    if not df.empty:downloads(df,'mangaluru_gmw_'+selection,'GMW v3 mapped extent pixels (CC BY 4.0); no field-validated habitat polygons')
    return z
def reefs():
    o=get('reef_stations');d=a.frame(o);lag=(datetime.now(timezone.utc).date()-datetime.fromisoformat(o['valid_through']).date()).days
    if lag>7:st.warning(f'Reef station status dated {lag} days ago; not current conditions.')
    st.caption('Provider Regional Virtual Station summaries. Coordinates are NOAA map markers for regions; not surveyed coral reef boundaries or point measurements.')
    c=st.columns(2);c[0].metric('Unique provider stations',len(d));c[1].metric('Stations with Alert Level 1–5',int((d.stress_code>=3).sum()))
    options=['All']+list(p.STRESS);selected=st.selectbox('Provider stress category',options);q=d if selected=='All' else d[d.stress==selected]
    st.bar_chart(d.stress.value_counts().reindex(list(p.STRESS),fill_value=0))
    mapped(q,'NOAA Coral Reef Watch • '+o['valid_through'],(-180,180,-45,45),'stress_code','Provider level code (0–7)','plasma',size=42);st.dataframe(q,hide_index=True);downloads(q,'crw_virtual_stations','NOAA regional satellite heat stress, not observed coral bleaching','stress_code','provider code')
def bleach():
    code=st.selectbox('Regional Virtual Station',['Lakshadweep, India','Maldives']);o=get('reef_lakshadweep' if 'Lakshadweep' in code else 'reef_maldives');d=a.frame(o);d['day']=pd.to_datetime(d.date)
    window=st.selectbox('History window',['Last 365 days','Last 5 years','Complete archive'])
    if window!='Complete archive':
        nd=365 if window.startswith('Last 365') else 365*5;q=d[d.day>=d.day.max()-pd.Timedelta(days=nd)]
    else:q=d
    st.caption('NOAA 90th-percentile HotSpot regional method, not a thermometer at the marker. DHW accumulates qualifying HotSpots in the previous 84 days; alert code is provider seven-day maximum, not a field bleaching report.')
    c=st.columns(3);c[0].metric('Latest SST (°C)',f'{q.iloc[-1].sst90_c:.2f}');c[1].metric('Latest DHW (°C-weeks)',f'{q.iloc[-1].dhw_c_weeks:.2f}');c[2].metric('Provider alert category',list(p.STRESS)[int(q.iloc[-1].alert_code)])
    fig,ax=plt.subplots(2,1,figsize=(10,5.2),sharex=True,layout='constrained');ax[0].plot(q.day,q.sst90_c,color='#087e9d');ax[0].set(ylabel='SST (°C)');ax[1].plot(q.day,q.dhw_c_weeks,color='#bd4c32');ax[1].axhline(4,c='#d69232',ls='--',label='4 °C-weeks');ax[1].axhline(8,c='#b44a4a',ls='--',label='8 °C-weeks');ax[1].legend();ax[1].set(ylabel='DHW (°C-weeks)',xlabel='Date (UTC)');show(fig);st.dataframe(q.drop(columns='day'),hide_index=True);downloads(q.drop(columns='day'),'crw_'+code.split(',')[0].lower(),'NOAA CRW regional historical timeline')
BOX={'global':(-180,180,-75,75),'india':(64,99,4,26),'karnataka':(71.9,75.65,11.9,15.65)}
LABEL={'chlorophyll':('Chlorophyll-a','mg/m³','viridis'),'kd490':('Diffuse attenuation Kd(490)','m⁻¹','cividis'),'spm':('Suspended particulate matter','mg/L','YlOrBr')}
def gridmap(d,title,region,field='value',label='',cmap='viridis',log=True):
    fig,ax=mapbase(BOX[region],title)
    if len(d):
        v=d[field].to_numpy(float);pos=v[v>0];norm=LogNorm(vmin=max(float(np.min(pos)),1e-9),vmax=float(np.max(v))) if log and len(pos) and np.max(pos)>np.min(pos) and np.min(v)>0 else None
        sc=ax.scatter(d.lon,d.lat,c=v,cmap=cmap,norm=norm,s=12 if region=='global' else 21 if region=='india' else 28,marker='s',linewidth=0,zorder=2)
        fig.colorbar(sc,ax=ax,label=label+(' (log scale)' if norm else ''),shrink=.83)
    show(fig)
def ocean(key):
    name,unit,cmap=LABEL[key];available=['global','india','karnataka'];available=[r for r in available if present(key+'_'+r)]
    if key=='chlorophyll' and present('chl_recent_karnataka'):
        mode=st.radio('Dataset',['Archived 9 km DINEOF (three-sensor)','Recent NOAA-20 VIIRS L3 (cloud gaps)'],horizontal=True)
    else:mode='Archived 9 km DINEOF (three-sensor)'
    prefix='chl_recent' if mode.startswith('Recent') else key
    available=[r for r in ('global','india','karnataka') if present(prefix+'_'+r)]
    region=st.selectbox('Region',available,index=available.index('karnataka') if 'karnataka' in available else 0,format_func=lambda x:x.title())
    o=get(prefix+'_'+region);d=a.frame(o);tt=st.selectbox('Provider valid time (UTC)',sorted(d.time.unique()),index=len(d.time.unique())-1);q=d[d.time==tt].copy()
    if prefix=='chl_recent' and (datetime.now(timezone.utc)-p.utc(o['valid_through'])).days>7:st.warning('The retained NOAA-20 product is more than 7 days old. This is not a current ocean-colour field.')
    st.caption('Satellite-derived surface ocean colour; displayed points are actual sampled grid locations, not interpolated pixels. DINEOF is a gap-filled product, including reconstructed values. No additional independent land mask is applied; nearshore cells may lie on the land side of the simplified reference coastline. Recent L3 has masked missing/cloud/land cells. Do not treat archived dates as live observations.')
    c=st.columns(3);c[0].metric('Valid displayed grid samples',len(q));c[1].metric('Sample median',f'{q.value.median():.3g} {unit}');c[2].metric('Sample maximum',f'{q.value.max():.3g} {unit}')
    gridmap(q,name+' • '+tt[:10],region,label=name+' ('+unit+')',cmap=cmap)
    if key=='kd490':
        q['e_fold_depth_m']=a.e_fold(q.value);st.caption('Kd(490) is light attenuation, not turbidity in NTU. 1/Kd is an idealized e-folding optical depth, not bathymetry.');st.metric('Median e-folding depth (m)',f'{q.e_fold_depth_m.median():.2f}')
    if key=='spm':st.caption('SPM is satellite-derived concentration, not river discharge, sediment flux or in-situ turbidity.')
    if key=='chlorophyll':st.caption('Chlorophyll-a is a pigment concentration estimate, not a direct algal species, biomass or toxin measurement.')
    st.dataframe(q,hide_index=True);q['name']=name;downloads(q,key+'_'+region,'NOAA ocean colour '+o['kind']+'; '+tt,'value',unit)
def water_quality():
    st.info('Research comparison only. These ocean-colour layers do not measure pathogens, toxins or compliance with water-quality standards. The matching step uses numeric provider cells without an independent marine land-mask or field-quality check.')
    o=[get(k+'_karnataka') for k in ('chlorophyll','kd490','spm')];q=a.exact_colocation(*o)
    st.caption('Exact matching UTC date, latitude and longitude across the three archived sources (no nearest-neighbour matching or resampling).')
    st.metric('Collocated valid cells',len(q))
    if not q.empty:
        st.dataframe(q.describe(),hide_index=False);fig,ax=plt.subplots(figsize=(9,4),layout='constrained');sc=ax.scatter(q.chlorophyll_mg_m3,q.spm_mg_l,c=q.kd490_m_inv,cmap='viridis',s=11);ax.set(xlabel='Chlorophyll-a (mg/m³)',ylabel='SPM (mg/L)',title='Collocated archive values (association only)');fig.colorbar(sc,ax=ax,label='Kd(490) (m⁻¹)');show(fig);downloads(q,'collocated_ocean_colour','Archived same-grid/date satellite retrievals; not water safety','chlorophyll_mg_m3','mg/m³')
    st.subheader('Authorized field sensor observations (optional)')
    st.download_button('Sensor CSV header template',(p.DATA/'sensor_template.csv').read_bytes(),'sensor_template.csv');f=st.file_uploader('Upload seawater sensor CSV',type=['csv'])
    if f:
        try:d=a.sensor_csv(f.getvalue());st.dataframe(d,hide_index=True);st.caption('User-supplied observations; no calibration or compliance assessment performed.');downloads(d,'authorized_sensor_data','User-supplied field data; not independently verified')
        except Exception as exc:st.error('Invalid CSV: '+str(exc))
def hab():
    o=get('chlorophyll_history');d=a.frame(o);times=sorted(d.time.unique())
    st.warning('Elevated chlorophyll screening only. No species identification, HAB detection, toxin measurement or safety alert. High concentrations can have non-HAB explanations; field/laboratory verification is required.')
    date=st.selectbox('Target date (UTC; at least 3 earlier epochs)',times[3:],index=len(times[3:])-1)
    ratio=st.slider('User-selected ratio to earlier sample median',1.,5.,2.,.25);minimum=st.slider('User-selected chlorophyll threshold (mg/m³)',0.,10.,1.,.25)
    q=a.chlorophyll_screen(o,date,ratio,minimum);z=q[q.screened].copy();c=st.columns(2);c[0].metric('Comparable cells',len(q));c[1].metric('Cells meeting both screen thresholds',len(z))
    st.caption('Earlier sampled epochs (not a climatology) are used for each exact grid location. Minimum 3 valid earlier samples; no temporal interpolation. Thresholds are exploratory, not regulatory.')
    gridmap(q,'Ratio to earlier sample median • '+date[:10],'karnataka','ratio_to_earlier_samples','Ratio','plasma',False);st.dataframe(z,hide_index=True)
    if len(z):z['name']='Elevated chlorophyll screening cell';downloads(z,'chlorophyll_screen','User-threshold screening, NOT confirmed blooms','ratio_to_earlier_samples','ratio')
def habitat():
    d=a.frame(get('gmw_history'));years=sorted(d.year.unique());start,end=st.select_slider('Compare mapped epochs (same GMW v3 method)',options=years,value=(years[0],years[-1]))
    if start==end:st.info('Choose two different epochs.')
    else:
        q=a.gmw_delta(d,start,end);st.dataframe(q.sort_values('change_km2'),hide_index=True);downloads(q,'gmw_net_extent_change','GMW historical net extent estimate change; not per-pixel field verification')
    st.subheader('Local map comparison (1996 and 2020)')
    selection=st.radio('Raster layer',['difference','1996','2020'],horizontal=True);stats=plot_habitat(selection);st.json(stats)
    st.caption('Map-only differences are not validated individual gains/losses. GMW recommends interpreting net extent rather than independent gain/loss totals. Identical mapped classes cannot establish that the habitat remained ecologically unchanged.')
def integrated():
    if st.button('Refresh NOAA reef station status (network required)'):
        try:o=p.refresh_reef();load.clear();st.success('Validated station date: '+o['valid_through'])
        except Exception as exc:st.warning('Refresh failed; previous verified archive retained. '+str(exc))
    keys=['gmw_history','gmw_v4','gmw_tiles','fsi_states','fsi_karnataka','reef_stations','reef_lakshadweep','reef_maldives','chlorophyll_karnataka','kd490_karnataka','spm_karnataka','chl_recent_karnataka']
    rows=[]
    for k in keys:
        if present(k):
            o,w=load(k);rows.append(dict(dataset=k,dated_coverage=o.get('valid_through'),valid_rows=len(o['rows']),source=w))
    st.dataframe(pd.DataFrame(rows),hide_index=True);st.caption('Separate dated archives, not a combined ecological health index. Refresh controls and GitHub workflow preserve previous validated data after failures.')
    status=p.DATA/'latest/refresh_status.json'
    if status.is_file():
        try:
            with st.expander('Last scheduled refresh results'):st.json(p.loadfile(status))
        except (ValueError,OSError,KeyError):st.warning('Refresh status checksum invalid; independent verified datasets remain available.')
    path=p.ROOT/'google_earth/coastal_v10j'
    for f in sorted(path.glob('*.kmz')):st.download_button(f'Google Earth • {f.stem.replace("_"," ")}',f.read_bytes(),f.name,'application/vnd.google-earth.kmz',key=f.name)
    for f in sorted(path.glob('*.kml')):st.download_button(f'Google Earth • {f.stem}',f.read_bytes(),f.name,'application/vnd.google-earth.kml+xml',key=f.name)
def page(n):
    st.title(TITLES[n]);st.caption(f'COASTAL-V1.0J • CH{n-400:03d} • Research visualization')
    dispatch={485:gmw,486:lambda:fsi(False),487:lambda:fsi(True),488:reefs,489:bleach,490:lambda:ocean('chlorophyll'),491:lambda:ocean('kd490'),492:lambda:ocean('spm'),493:water_quality,494:hab,495:habitat,496:integrated}
    try:dispatch[n]()
    except (OSError,ValueError,KeyError) as exc:st.error(f'Dataset or calculation unavailable: {exc}')

"""Interactive CPU-rendered research dashboards (no WebGL)."""
import json,io
from collections import Counter
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from . import providers as p,analysis as a,exports as e
TITLES={461:'Global Tide Gauge Monitoring',462:'Indian Coastal Tide Stations',463:'Mangaluru Coastal Water Level Monitor',464:'Astronomical Tide Prediction',465:'Observed Tidal Residual Analysis',466:'Storm Surge Research Estimation',467:'Satellite Radar Altimetry',468:'Coastal Sea Level Rise',469:'Extreme Sea Level Statistics',470:'Coastal Inundation Research Model',471:'Observation and Forecast Comparison',472:'Integrated Coastal Observation Dashboard'}
@st.cache_data(ttl=300,show_spinner=False)
def load(n):return p.load(n)
@st.cache_data(show_spinner=False)
def coastline():return json.loads((p.DATA/'archive/natural_earth_coastlines.geojson').read_text())['features']
def get(n):
    o,where=load(n);st.caption(f"{o.get('kind','Data status')} • {where} • valid through {p.freshness(o) or 'see metadata'}")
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
def station_select():
    code=st.selectbox('NOAA tide-gauge station',list(p.STATIONS),format_func=lambda x:f'{p.STATIONS[x]} ({x})')
    return get('tide_'+code)
def linepair(o,q,title):
    fig,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(pd.to_datetime(q.time,utc=True),q.observed_m,label='Observed',color='#19748f');col='predicted_m' if 'predicted_m' in q else 'forecast_m'
    ax.plot(pd.to_datetime(q.time,utc=True),q[col],label='Astronomical prediction' if col=='predicted_m' else 'Uploaded forecast',color='#d07831');ax.set(title=title,ylabel='Water level (m; same local datum)',xlabel='UTC');ax.legend();ax.grid(alpha=.2);show(fig)
def residualplot(q,title):
    fig,ax=plt.subplots(figsize=(10,3.5),layout='constrained');ax.plot(pd.to_datetime(q.time,utc=True),q.residual_m,c='#326e8a');ax.axhline(0,c='#64748b',lw=.8);ax.fill_between(pd.to_datetime(q.time,utc=True),q.residual_m,0,color='#79a9bf',alpha=.25);ax.set(title=title,ylabel='Observed − predicted (m)',xlabel='UTC');ax.grid(alpha=.2);show(fig)
def monthly_plot(ax,rows):
    x=rows.copy();x.index=pd.to_datetime(x.month);x=x.reindex(pd.date_range(x.index.min(),x.index.max(),freq='MS'));ax.plot(x.index,x.rlr_mm,c='#19748f',lw=1)
def gauge_rows():
    rows=[]
    for code in p.STATIONS:
        o,w=load('tide_'+code);obs,pred=a.frames(o);last=obs.iloc[-1] if len(obs) else None
        if last is not None:rows.append(dict(**o['station'],time=last.time,observed_m=float(last.value_m),quality=last.quality,cache=w))
    return pd.DataFrame(rows)
def global_gauges():
    o=get('psmsl');d=pd.DataFrame(o['catalog'])
    st.metric('Historical PSMSL RLR station catalogue',len(d));st.caption('Catalogue locations do not establish current operation or live availability.')
    view=st.radio('Map layer',['Global historical station catalogue','Latest NOAA sample (six US gauges)'],horizontal=True)
    if view.startswith('Global'):
        mapped(d,'PSMSL RLR station catalogue',size=10);downloads(d,'global_gauge_catalog','PSMSL historical catalogue; not live availability.')
        st.dataframe(d,hide_index=True)
    else:
        q=gauge_rows();st.metric('Stations with screened observation',len(q));mapped(q,'Six NOAA gauges: latest screened observation');st.dataframe(q,hide_index=True);downloads(q,'noaa_latest','NOAA observations; local station MSL, different stations have different datums.','observed_m','m')
def india():
    o=get('psmsl');d=pd.DataFrame(o['catalog']);q=d[d.india].copy();st.metric('Indian mainland and island RLR catalogue locations',len(q));mapped(q,'Indian coastal RLR catalogue',(66,96,5,25),size=42)
    options=[r for r in q.itertuples() if r.id in o['series']]
    ids={r.id:r.name for r in options};code=st.selectbox('Historical station',list(ids),format_func=lambda x:ids[x]+' ('+x+')')
    stn=q[q.id==code].iloc[0];rows=pd.DataFrame(o['series'][code])
    if stn.attention=='Y':st.warning('PSMSL station has an attention flag. Read station-specific documentation before analysis.')
    fig,ax=plt.subplots(figsize=(10,3.7),layout='constrained');monthly_plot(ax,rows);ax.set(title=stn['name']+' • monthly RLR means',ylabel='RLR (mm; station-local)',xlabel='Calendar month');ax.grid(alpha=.2);show(fig)
    st.link_button('PSMSL station documentation','https://psmsl.org/data/obtaining/stations/'+code+'.php')
    st.dataframe(rows,hide_index=True);downloads(q,'india_rlr_stations','PSMSL historical station metadata; not live.') 
def mangaluru():
    o=get('psmsl');q=pd.DataFrame(o['series']['1423']);s=next(v for v in o['catalog'] if v['id']=='1423')
    st.warning('No authenticated live Mangaluru gauge observations included. Historical data below must not be interpreted as current coastal water levels.')
    st.metric('Available monthly RLR observations',len(q));st.metric('Latest archived calendar month',q.month.max());st.caption('PSMSL station 1423 • Survey of India • Panambur • 12.916667° N, 74.800000° E')
    mode=st.radio('Mangaluru data source',['PSMSL historical monthly means','Authorized local observation/prediction CSV'])
    if mode.startswith('PSMSL'):
        fig,ax=plt.subplots(figsize=(10,4),layout='constrained');monthly_plot(ax,q);ax.set(title='Mangalore (Panamburu) • historical monthly RLR',ylabel='Local RLR (mm)',xlabel='Calendar month');ax.grid(alpha=.2);show(fig)
        st.dataframe(q,hide_index=True);downloads(q,'panambur_monthly','PSMSL station 1423')
        mapped(pd.DataFrame([s]),'Mangaluru/Panambur gauge location',(73.5,76,11.8,14.2),size=70)
    else:
        st.caption('Both series must already use the same documented local vertical datum, in metres. User supplies authorized data; not independently verified.')
        st.download_button('CSV template',(p.DATA/'local_tide_template.csv').read_bytes(),'local_tide_template.csv')
        f=st.file_uploader('Local observations and predictions CSV',type='csv')
        if f is not None:
            local=a.import_local(f.getvalue());linepair({},local,'User-supplied local water levels');residualplot(local,'User-supplied residual');downloads(local,'local_mangaluru','User-supplied values')
    st.link_button('INCOIS tide gauge network',p.INCOIS);st.link_button('IOC Mangalore station',p.IOC);st.link_button('PSMSL 1423 archive','https://psmsl.org/data/obtaining/stations/1423.php')
def prediction():
    o=station_select();q=pd.DataFrame(o['pred']);st.info('NOAA astronomical tide predictions are not total-water-level forecasts and do not include storm surge. Same station-local MSL datum as observations.')
    day=st.selectbox('Prediction calendar day (UTC)',sorted(q.time.str[:10].unique()),index=len(q.time.str[:10].unique())-1);q=q[q.time.str.startswith(day)]
    fig,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(pd.to_datetime(q.time,utc=True),q.value_m,color='#315ba7');ax.set(title=o['station']['name']+' • astronomical prediction',ylabel='m above local MSL',xlabel='UTC');ax.grid(alpha=.2);show(fig)
    st.metric('Maximum sampled tide prediction (m)',f'{q.value_m.max():.3f}');st.dataframe(q,hide_index=True);downloads(q,'prediction','Astronomical tide predictions')
def residual():
    o=station_select();strict=st.checkbox('Exclude tolerance-flagged / unknown-quality observations',True);q=a.matched(o,strict)
    st.caption('Exact UTC matching, same NOAA station-local MSL. Preliminary observations may be revised. Residual includes non-tidal effects, model errors and measurement error, not storm surge alone.')
    if q.empty:st.warning('No matched samples');return
    st.metric('Matched time samples',len(q));linepair(o,q,'Observed and astronomical water levels');residualplot(q,'Non-tidal residual');st.json(a.stats(q));downloads(q,'tidal_residual','Observed minus predicted')
def surge():
    mode=st.radio('Research dataset',['Historical Hurricane Sandy (The Battery, 2012)','Recent NOAA sampled residual'],horizontal=True)
    o=get('historical') if mode.startswith('Historical') else station_select()
    q=a.matched(o)
    st.warning('Research diagnostic only: observed minus predicted tide is not a pure storm-surge measurement or a surge forecast. No flood or evacuation decisions.')
    if not q.empty:
        st.metric('Maximum matched positive residual (m)',f'{q.residual_m.max():.3f}');linepair(o,q,'Historical / sampled water-level comparison');residualplot(q,'Non-tidal residual');downloads(q,'surge_residual','Research residual, not a pure surge estimate')
    h=st.slider('Hypothetical atmospheric pressure (hPa)',850.,1050.,995.,1.);st.metric('Equilibrium inverse-barometer response (m)',f'{a.pressure_response(h):+.3f}')
    st.caption('Educational static pressure response relative to 1013.25 hPa at 1025 kg/m³; ignores winds, bathymetry and coastal dynamics. Do not add to observed water level.')
def altimetry():
    o=get('altimetry');d=pd.DataFrame(o['rows']);region=st.radio('Map region',['Northern Indian Ocean','Global'],horizontal=True)
    q=d[d.grid==('global' if region=='Global' else 'regional')];st.metric('SLA samples',len(q));mapped(q,'NOAA RADS mapped satellite SLA',(-180,180,-78,78) if region=='Global' else (40,105,-20,30),'sla_m','Sea-level anomaly (m)','coolwarm',size=16)
    st.caption('Daily multi-mission optimally interpolated 0.25° field; thinned sample grid. SLA is relative to the altimeter product reference mean, NOT tide-gauge local MSL or land datum. No direct datum-incompatible validation.')
    downloads(q,'satellite_sla','NOAA RADS mapped SLA, '+o['last_time'],'sla_m','m');st.dataframe(q.head(500),hide_index=True)
def sea_rise():
    o=get('psmsl');cat={x['id']:x for x in o['catalog']};opt=sorted(o['series'],key=lambda k:cat[k]['name']);code=st.selectbox('RLR history station',opt,index=opt.index('1423'),format_func=lambda k:cat[k]['name']+' ('+k+')')
    rows=o['series'][code];d=a.annual_rlr(rows)
    if cat[code]['attention']=='Y':st.warning('Station-level PSMSL attention flag. Trend is exploratory; examine datum and station documentation.')
    st.caption('Uses the arithmetic mean of all 12 monthly values in each year with flag 000; gaps remain absent. Relative sea level includes vertical land motion; simple OLS slope, no autocorrelation-corrected uncertainty or attribution.')
    if d.empty:st.warning('No complete unflagged calendar years');return
    start,end=st.slider('Annual analysis window',int(d.year.min()),int(d.year.max()) if d.year.max()>d.year.min() else int(d.year.min())+1,(int(d.year.min()),int(d.year.max())));q=d[d.year.between(start,end)]
    stat=a.trend(q);fig,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(q.year,q.annual_mm,'o',color='#18748b',ms=4)
    if stat:ax.plot(q.year,stat['fit'],ls='--',color='#c36b31');st.metric('OLS relative trend (mm/year)',f"{stat['rate_mm_year']:+.3f}");st.metric('Complete calendar years',stat['years'])
    else:st.warning('At least 10 complete years spanning 10 years required for trend.')
    ax.set(title=cat[code]['name']+' • complete-year means',xlabel='Year',ylabel='Annual RLR (mm)');ax.grid(alpha=.2);show(fig);downloads(q,'annual_sea_level','PSMSL relative sea level')
def extreme():
    mode=st.radio('Observation archive',['Recent NOAA samples','2012 historical case'],horizontal=True);o=station_select() if mode.startswith('Recent') else get('historical')
    x,_=a.frames(o);q=x.rename(columns={'value_m':'observed_m'});lim=st.slider('Descriptive threshold (m above local MSL)',-2.,4.,.5,.1);s=a.extremes(q,lim)
    if s is None:st.warning('No usable observation');return
    st.metric('Observed peak (m)',f"{s['max_m']:.3f}");st.metric('Samples strictly above threshold',s['above_samples'])
    st.caption('Empirical percentiles from a short available observation window; not return periods, design flood levels, exceedance probabilities or forecasts. Sample counts do not imply duration if gaps exist.')
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained');ax.hist(q.observed_m,bins=24,color='#297f98');ax.axvline(lim,ls='--',c='#c3733d',label='Selected threshold');ax.set(xlabel='Observed level (m, local MSL)',ylabel='Samples');ax.legend();show(fig);st.json(s);downloads(q,'extreme_water_samples','Short-window descriptive observations')
def inundation():
    mode=st.radio('Terrain input',['Hypothetical educational grid','Authorized regular-grid elevation CSV'])
    st.warning('Static 4-neighbor connected water-level scenario, not a hydrodynamic inundation prediction. No named real locations or emergency use. No waves, tides, rainfall, drainage, friction or time propagation.')
    if mode.startswith('Hypothetical'):z,seed=a.demo_grid()
    else:
        st.caption('Grid elevation and imposed level must use the same vertical datum. Sea seeds identify open-water boundary cells; blank elevations block connectivity.')
        st.download_button('Download elevation CSV template',(p.DATA/'dem_template.csv').read_bytes(),'dem_template.csv')
        f=st.file_uploader('Rectangular elevation grid CSV',type='csv')
        if not f:return
        z,seed=a.parse_dem(f.getvalue())
    h=st.slider('Imposed water level (m in input datum)',-1.,5.,1.2,.1);wet,depth=a.connected_inundation(z,seed,h);st.metric('Connected cells at or below imposed level',int(wet.sum()))
    fig,axs=plt.subplots(1,2,figsize=(10,4.2),layout='constrained');c=axs[0].imshow(z,origin='lower',cmap='terrain');fig.colorbar(c,ax=axs[0],label='Elevation (m)');axs[0].set_title('Input grid (no geolocation)');c=axs[1].imshow(np.ma.masked_invalid(depth),origin='lower',cmap='Blues',vmin=0,vmax=max(.01,float(np.nanmax(depth)) if wet.any() else .01));fig.colorbar(c,ax=axs[1],label='Scenario depth (m)');axs[1].set_title('Connected cells only');show(fig)
    yy,xx=np.indices(z.shape);q=pd.DataFrame({'row':yy.ravel(),'col':xx.ravel(),'elevation_m':z.ravel(),'connected':wet.ravel(),'scenario_depth_m':depth.ravel()});downloads(q,'connected_grid_scenario','Hypothetical or authorized grid; no geolocation')
def validation():
    o=station_select();mode=st.radio('Comparison source',['NOAA astronomical tide baseline','Authorized issued forecast CSV'])
    st.caption('Comparison uses matching UTC instants and identical documented station-local MSL. Error is observation minus prediction/forecast. NOAA tide predictions are not forecast-of-total-water-level skill.')
    if mode.startswith('NOAA'):q=a.matched(o)
    else:
        st.download_button('Forecast CSV template',(p.DATA/'forecast_template.csv').read_bytes(),'forecast_template.csv');st.caption('Forecast issue must not be later than valid time. User is responsible for authentic historical forecast and datum; no offshore-to-gauge transformation.')
        f=st.file_uploader('Issued station-local forecast CSV',type='csv')
        if f is None:return
        d=a.import_forecast(f.getvalue(),o['station']['id'],o['datum']);q=a.compare_forecast(o,d)
    if q.empty:st.warning('No valid paired samples');return
    s=a.stats(q);c=st.columns(3);c[0].metric('Matched samples',s['n']);c[1].metric('MAE (m)',f"{s['mae_m']:.3f}");c[2].metric('RMSE (m)',f"{s['rmse_m']:.3f}")
    linepair(o,q,'Same-station comparison');residualplot(q,'Signed error');downloads(q,'same_station_validation','Tide baseline or authorized issued forecast comparison')
def dashboard():
    d=gauge_rows();o=get('psmsl');slo,_=load('altimetry')
    c=st.columns(3);c[0].metric('PSMSL catalogue',len(o['catalog']));c[1].metric('NOAA stations sampled',len(d));c[2].metric('Altimetry points',len(slo['rows']))
    st.caption('Each source has its own valid time and datum; do not combine absolute station levels, RLR and altimetry SLA.')
    if st.button('Refresh NOAA stations and altimetry now'):
        with st.spinner('Retrieving validated public data…'):r=p.refresh()
        st.json(r);load.clear();st.rerun()
    status,_=load('refresh_status');st.json(status);mapped(d,'NOAA sampled stations');st.dataframe(d,hide_index=True)
    st.link_button('INCOIS tide gauge network',p.INCOIS);st.link_button('IOC Mangalore catalogue',p.IOC)
    st.caption('Refresh attempts are independently logged. A provider failure retains the prior dated snapshot. Public Indian realtime records not available in this release.')
FUN={461:global_gauges,462:india,463:mangaluru,464:prediction,465:residual,466:surge,467:altimetry,468:sea_rise,469:extreme,470:inundation,471:validation,472:dashboard}
def page(n):
    st.title(TITLES[n]);st.caption(f'COASTAL-V1.0H • CH{n-400:03d} • Research / educational visualization')
    try:FUN[n]()
    except (OSError,ValueError,KeyError,TypeError) as exc:st.error('Data unavailable or invalid: '+str(exc))

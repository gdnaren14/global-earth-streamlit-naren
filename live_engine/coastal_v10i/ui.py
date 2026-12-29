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
TITLES={
473:'Global Shoreline Monitoring',474:'Indian Coastal Erosion Analysis',475:'Karnataka Coastline Monitoring',476:'Mangaluru Shoreline Change',477:'Estuary Dynamics',478:'River Sediment Discharge',479:'Longshore Sediment Transport',480:'Coastal Bathymetry Analysis',481:'Coastal Wave Energy',482:'Satellite Shoreline Change Detection',483:'Coastal Vulnerability Assessment',484:'Integrated Coastal Geomorphology Dashboard'}
def simpleline(d,x,y,title,ylabel):
    fig,ax=plt.subplots(figsize=(10,3.8),layout='constrained')
    ax.plot(d[x],d[y],c='#147e91',lw=1.5);ax.grid(alpha=.22);ax.set(title=title,ylabel=ylabel,xlabel='UTC' if x=='time_dt' else x);show(fig)
def heritage(india=False):
    o=get('heritage');d=pd.DataFrame(o['rows'])
    if india:
        d=d[d.country=='India'];st.warning('India coverage in this specific study is restricted to selected heritage sites; absent coastal districts are not zero-erosion districts. No Karnataka transects in this archive.')
    else:st.caption('Selected coastal Natural World Heritage sites, not a complete global coastline inventory.')
    st.metric('Archived transects in geographic selection',len(d))
    st.caption('Historical Landsat-derived 1984–2016 (site-specific years). Source OLS rates (m/year); negative is recessional. Strong linearity alone is not proof of a causal process.')
    country=st.selectbox('Country', ['All']+sorted(d.country.unique())) if not india else 'India'
    if country!='All':d=d[d.country==country]
    site=st.selectbox('Natural World Heritage site',['All']+sorted(d.name.unique()))
    if site!='All':d=d[d.name==site]
    cls=st.radio('Linearity screening',['StrongLin','All transects'],horizontal=True)
    if cls=='StrongLin':d=d[d.linearity=='StrongLin'].copy()
    if d.empty:st.warning('No transects in this selection');return
    threshold=st.slider('Stable-band threshold (m/year)',0.,3.,.5,.1)
    d['trend_class']=a.trend_classes(d,threshold)
    st.metric('Selected transects',len(d));st.bar_chart(d.trend_class.value_counts())
    box=(66,96,5,25) if india and site=='All' else (-180,180,-80,82) if site=='All' else (max(-180,d.lon.min()-1),min(180,d.lon.max()+1),max(-90,d.lat.min()-1),min(90,d.lat.max()+1))
    mapped(d,'Historical transect regression rates',box,'rate_m_year','OLS rate (m/year)','coolwarm',size=9)
    st.dataframe(d,hide_index=True);downloads(d,'india_shoreline_transects' if india else 'heritage_transects','Sabour et al. 2020, CC BY 4.0. Historical selected heritage sites, not current erosion.', 'rate_m_year','m/year')
def bathymap(o,box=(73,75,12.5,15),title='NOAA ETOPO 2022 • sampled land and seafloor elevation',field='z'):
    fig,ax=mapbase(box,title)
    z=np.array(o['z']) if field=='z' else a.slope_grid(o)
    if field=='z':
        from matplotlib.colors import LinearSegmentedColormap,TwoSlopeNorm
        cm=LinearSegmentedColormap.from_list('relief',['#153b70','#327eb3','#b1ddea','#8cba8a','#c6b78a','#82745a'])
        mesh=ax.pcolormesh(o['lon'],o['lat'],z,cmap=cm,norm=TwoSlopeNorm(vcenter=0,vmin=float(z.min()),vmax=float(z.max())),shading='auto',alpha=.9,zorder=0)
        ax.contour(o['lon'],o['lat'],z,levels=[0],colors='#335566',linewidths=.65,zorder=1)
    else:mesh=ax.pcolormesh(o['lon'],o['lat'],z,cmap='magma',shading='auto',alpha=.9,zorder=0)
    fig.colorbar(mesh,ax=ax,shrink=.85,label='Elevation (m, positive up)' if field=='z' else 'Broad grid slope (°)')
    return fig,ax
def wave_data():
    o=get('wave');d=a.wave_frame(o)
    if datetime.fromisoformat(o['valid_through'])<=datetime.now(timezone.utc):st.warning('Bundled/retained forecast is expired. This is historical model output, not current conditions.')
    return o,d
def wave_slice(d):
    times=sorted(d.time.unique())
    tt=st.select_slider('Forecast valid time (UTC)',options=times,value=times[0])
    return d[d.time==tt].copy()
def karnataka():
    o=get('bathy');st.caption('ETOPO 2022, 15 arcsecond source sampled every fourth cell (~1 arcminute); western coastal Karnataka subset, not an engineering DEM or shoreline survey.')
    _,d=wave_data();q=wave_slice(d);q=q[q.name.str.contains('Mangaluru|Udupi|Honnavar|Karwar')]
    fig,ax=bathymap(o);ax.scatter(q.lon,q.lat,c=q.power_kw_m,cmap='plasma',s=64,ec='white',zorder=3)
    for r in q.itertuples():ax.annotate(r.name.split()[0],(r.lon,r.lat),xytext=(4,5),textcoords='offset points',fontsize=8)
    show(fig);st.dataframe(q[['name','time','lat','lon','wave_height','wave_period','power_kw_m']],hide_index=True)
    st.caption('Actual provider model grid points; names denote nearby geographic regions. Offshore wave values are not beach breaker heights or local erosion observations.')
    downloads(q,'karnataka_offshore','Model forecast at offshore grid cells, approximate wave power.','power_kw_m','kW/m')
def paired():
    try:return p.load_pair()
    except (OSError,ValueError,KeyError):return None
def satellite(change=True):
    o=get('catalogue');d=pd.DataFrame(o['rows'])
    pair=paired()
    if pair is None:
        st.warning('Historical scene metadata is available, but verified paired image pixels are not bundled. No local shoreline estimate is displayed.')
        st.dataframe(d[['id','datetime','scene_cloud_pct']],hide_index=True)
        st.caption('To process image pixels, run the optional Sentinel crop script after downloading the STAC source metadata. Scene-wide cloud percentages do not measure crop cloud coverage.')
        return
    ar,meta=pair;st.json({k:v for k,v in meta.items() if k!='sha256'})
    method=st.radio('Water classification',['Provider SCL water class','Strict NDWI (nonnegative scaled reflectance only)'])
    threshold=st.slider('NDWI water threshold',-.4,.4,0.,.025) if method.startswith('Strict') else 0.
    q,masks=a.waterline_pair(ar,meta,threshold,'ndwi' if method.startswith('Strict') else 'scl')
    st.caption('Sentinel-2 L2A provider scene-classification (SCL) water class by default, sampled to common 20 m UTM grid. Strict NDWI optional: the catalog scale/offset yields negative offshore reflectance in these assets, so this test may produce no comparable rows; no arbitrary reflectance correction applied. SCL mask keeps vegetation, bare and water classes. Connected western ocean, first 3 valid nonwater pixels. No tidal correction, shoreline datum or subpixel fitting.')
    fig,axes=plt.subplots(1,2,figsize=(11,6),layout='constrained')
    for i,ax in enumerate(axes):
        idx,v,w=masks[i];image=np.where(v,w.astype(float),np.nan);ax.imshow(image,cmap='BrBG_r',vmin=0,vmax=1,extent=[ar['x'][0]-10,ar['x'][-1]+10,ar['y'][-1]-10,ar['y'][0]+10]);ax.set(title=meta['scenes'][i]['datetime'][:10]+' • candidate water mask',xlabel='UTM east (m)',ylabel='UTM north (m)');ax.ticklabel_format(style='plain',useOffset=False)
        if not q.empty:ax.scatter(q['x_a' if i==0 else 'x_b'],ar['y'][q.row.to_numpy(int)],s=1.2,c='#ec7347',label='Candidate edge');ax.legend(loc='lower right')
    show(fig)
    for i,(_,v,w) in enumerate(masks):st.metric(f"Valid screened pixels, {meta['scenes'][i]['datetime'][:10]}",f'{100*v.mean():.1f}%')
    if q.empty:st.warning('No comparable candidate rows for the selected threshold');return
    if change:
        st.metric('Matched candidate rows',len(q));st.metric('Median eastward coordinate difference (m)',f'{q.eastward_m.median():+.1f}')
        mapped(q,'Paired image waterline coordinate differences (not erosion)',(74.76,74.88,12.83,13),'eastward_m','Eastward difference (m)','coolwarm',size=7)
        st.warning('Eastward displacement approximately landward for west-facing straight beach only. Tides, swash, clouds, structures, estuary channels and geolocation can dominate differences. Do not interpret as net erosion or a rate.')
    st.dataframe(q,hide_index=True);downloads(q,'candidate_waterline_pair','Sentinel-2 historical candidate waterline differences; not surveyed shoreline or erosion.','eastward_m','m')
def estuary():
    st.info('Conceptual conservative two-endmember mixing and V/Q flushing proxy (not a calibrated estuary model). Parameters below are hypothetical, not observations of Netravati/Gurupura.')
    v=st.number_input('Hypothetical estuary volume (m³)',min_value=1.,value=2e7,step=1e6);q=st.number_input('Hypothetical river discharge (m³/s)',min_value=.01,value=100.,step=10.);r=st.number_input('River endmember salinity',0.,25.,0.);s=st.number_input('Marine endmember salinity',25.1,45.,35.);c=st.slider('Mixture salinity',r,s,(r+s)/2)
    out=a.estuary(v,q,r,s,c);st.metric('Volume / river-flow timescale (days)',f"{out['flushing_days']:.2f}");st.metric('Conservative freshwater fraction',f"{100*out['freshwater_fraction']:.1f}%")
    d=pd.DataFrame(dict(salinity=np.linspace(r,s,101)));d['freshwater_fraction']=(s-d.salinity)/(s-r);simpleline(d,'salinity','freshwater_fraction','Two-endmember dilution','Freshwater fraction')
    st.caption('Tidal exchange, stratification, salt fluxes and residence-time distributions omitted; not applicable for operational water quality decisions.')
def river():
    st.warning('No screened local suspended-sediment/discharge series bundled. Import authorized synchronous measurements; no fabricated regional sediment load.')
    st.download_button('CSV header template',(p.DATA/'sediment_template.csv').read_bytes(),'sediment_template.csv')
    f=st.file_uploader('Measured discharge and suspended-sediment concentration CSV',type='csv')
    if f:
        try:
            d=a.sediment_csv(f.getvalue());st.dataframe(d,hide_index=True);simpleline(d,'time_utc','instantaneous_equivalent_t_day','User-supplied instantaneous equivalent flux','t/day equivalent');downloads(d,'user_suspended_sediment','User-supplied, not independently verified')
        except Exception as exc:st.error(f'Invalid CSV: {exc}')
    q=st.number_input('Hypothetical discharge (m³/s)',0.,1e6,100.);c=st.number_input('Hypothetical concentration (mg/L)',0.,1e6,50.)
    st.metric('Illustrative instantaneous equivalent suspended load (t/day)',f'{a.sediment(q,c):.2f}');st.caption('Q × C × 0.0864. Rate equivalence, not measured daily total; bedload and missing time intervals excluded.')
def longshore():
    _,d=wave_data();name=st.selectbox('Offshore model point',sorted(d.name.unique()));q=d[d.name==name].copy()
    yaw=st.slider('Hypothetical seaward-normal bearing (° clockwise from north)',0,359,270)
    q['signed_alongshore_proxy_kw_m']=a.alongshore(q.power_kw_m,q.wave_direction,yaw);q['time_dt']=pd.to_datetime(q.time,utc=True)
    st.warning('Signed directional wave-power proxy, not sediment transport rate. Uses offshore model waves, not breaking waves; shoreline orientation is user-specified and not measured. Incoming direction-from; positive clockwise relative to landward normal. Offshore incidence omitted.')
    simpleline(q,'time_dt','signed_alongshore_proxy_kw_m','Directional power sensitivity','kW/m (signed proxy)');st.dataframe(q,hide_index=True)
    st.download_button('Download calculation CSV',q.to_csv(index=False),'longshore_proxy.csv')
def bathy():
    o=get('bathy');mode=st.radio('Layer',['Elevation / bathymetry','Broad grid slope'],horizontal=True);fig,ax=bathymap(o,field='z' if mode.startswith('Elevation') else 'slope');show(fig)
    z=np.asarray(o['z']);ys=np.array(o['lat']);lat=st.select_slider('Cross-shore profile latitude',options=ys.tolist(),value=float(ys[len(ys)//2]),format_func=lambda x:f'{x:.4f}° N')
    i=int(np.argmin(abs(ys-lat)));d=pd.DataFrame(dict(lon=o['lon'],lat=ys[i],elevation_m=z[i],slope_deg=a.slope_grid(o)[i]));simpleline(d,'lon','elevation_m','East–west grid profile','Elevation (m)')
    st.caption('ETOPO is a gridded elevation model, not contemporary water depth or charting data. Coarse spacing obscures beaches, ports and channels; gradient is finite difference on sampled grid.');downloads(d,'etopo_profile','ETOPO 2022 sampled model elevation','elevation_m','m')
def energy():
    _,d=wave_data();q=wave_slice(d);mapped(q,'Offshore wave power proxy at model cells',(65,85,5,22),'power_kw_m','Deep-water proxy (kW/m)','plasma',size=110)
    name=st.selectbox('Time series location',sorted(d.name.unique()));ts=d[d.name==name].copy();ts['time_dt']=pd.to_datetime(ts.time,utc=True);simpleline(ts,'time_dt','power_kw_m','Hourly offshore wave power proxy','kW/m')
    st.caption('ρg²Hs²T/(64π) using modeled mean period instead of energy period. Deep-water approximation only; not wave-device output, surf-zone energy or observed flux.')
    st.dataframe(q,hide_index=True);downloads(q,'offshore_wave_power','Open-Meteo marine model forecast; deep-water mean-period proxy.','power_kw_m','kW/m')
def vulnerability():
    st.warning('Indicator exploration ONLY. No validated vulnerability or flood-risk score, population exposure, shoreline engineering data, measured retreat or hazard warnings.')
    _,d=wave_data();q=wave_slice(d);limit=st.slider('User-selected offshore power screening threshold (kW/m)',0.,100.,10.)
    q['above_user_power_threshold']=q.power_kw_m>=limit
    st.metric('Model cells at/above selected threshold',int(q.above_user_power_threshold.sum()))
    mapped(q,'Offshore wave-power indicator (not risk)',(65,85,5,22),'power_kw_m','kW/m','plasma',size=70)
    st.dataframe(q[['name','lat','lon','time','power_kw_m','above_user_power_threshold']],hide_index=True)
    st.caption('Other indicators required before a scientific vulnerability assessment: surveyed shoreline trends, relative sea level, geomorphology, beach slope, tidal range, exposure and validated weighting. Not combined here.')
def integrated():
    if st.button('Fetch latest marine model forecast (network required)'):
        try:
            o=p.refresh_wave();load.clear();st.success('Validated local refresh: '+o['valid_through'])
        except Exception as exc:st.warning('Refresh failed; previous verified forecast remains available. '+str(exc))
    st.caption('Manual refresh updates this running app instance. Scheduled GitHub Actions publishes persistent snapshots and rebuilds the downloadable atlas. No automatic satellite reprocessing.')
    h=get('heritage');b=get('bathy');_,w=wave_data();c=get('catalogue')
    cols=st.columns(3);cols[0].metric('Historical transects',len(h['rows']));cols[1].metric('ETOPO samples',len(b['lat'])*len(b['lon']));cols[2].metric('Wave forecast hourly rows',len(w))
    st.metric('Sentinel catalogue entries',len(c['rows']));st.write('Verified paired satellite crop: '+('available' if paired() else 'not available; catalogue metadata only'))
    q=wave_slice(w);fig,ax=bathymap(b);ax.scatter(q.lon,q.lat,s=40,c='#d54e33');show(fig)
    st.caption('Source periods are independent; no co-temporal or causal correlation inferred.')
    path=p.ROOT/'google_earth/coastal_v10i'
    for f in sorted(path.glob('*.kmz')):st.download_button(f'Google Earth • {f.stem.replace("_"," ")}',f.read_bytes(),f.name,'application/vnd.google-earth.kmz',key=f.name)
    for f in sorted(path.glob('*.kml')):st.download_button(f'Google Earth • {f.stem}',f.read_bytes(),f.name,'application/vnd.google-earth.kml+xml',key=f.name)
def page(n):
    st.title(TITLES[n]);st.caption(f'COASTAL-V1.0I • CH{n-400:03d} • Research / educational visualization')
    dispatch={473:lambda:heritage(False),474:lambda:heritage(True),475:karnataka,476:lambda:satellite(True),477:estuary,478:river,479:longshore,480:bathy,481:energy,482:lambda:satellite(False),483:vulnerability,484:integrated}
    try:dispatch[n]()
    except (OSError,ValueError,KeyError) as exc:st.error(f'Dataset or calculation unavailable: {exc}')

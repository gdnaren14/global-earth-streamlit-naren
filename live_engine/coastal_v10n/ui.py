"""Streamlit dashboards: server-side rendering; no WebGL dependency."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from . import providers as p,analysis as a
TITLE={533:'Global Ocean Biogeochemistry Monitor',534:'Ocean Acidification Monitor',535:'Ocean pH Distribution',536:'Ocean Carbon Dioxide Monitor',537:'Air–Sea Carbon Exchange',538:'Marine Carbon Cycle Simulation',539:'Ocean Alkalinity Monitor',540:'Ocean Nitrate Distribution',541:'Ocean Phosphate Distribution',542:'Ocean Silicate Distribution',543:'Arabian Sea Oxygen Minimum Zone',544:'Integrated Marine Biogeochemistry Digital Twin'}
LAYERS={535:'ph',539:'alkalinity',540:'nitrate',541:'phosphate',542:'silicate'}
@st.cache_data(show_spinner=False)
def cached(path,mtime):
    return p.read(Path(path))
def load(k):
    try:
        for folder,kind in [(p.DATA/'latest','Refreshed provider snapshot'),(p.ARCH,'Bundled provider archive')]:
            path=folder/(k+'.json')
            try:return cached(str(path),path.stat().st_mtime_ns),kind
            except (OSError,ValueError,KeyError,TypeError):continue
    except (OSError,ValueError):pass
    st.error(f'Dataset {k} unavailable. Restore data/coastal_v10n/archive/{k}.json.')
    st.stop()
@st.cache_data(show_spinner=False)
def coast():
    f=p.ARCH/'natural_earth_coastlines.geojson'
    obj=json.loads(f.read_text());lines=[]
    for feature in obj['features']:
        g=feature['geometry']
        if g['type']=='LineString':lines.append(g['coordinates'])
        elif g['type']=='MultiLineString':lines.extend(g['coordinates'])
    return lines
def provenance(o,mode):
    st.caption(f"{mode} · {o['kind']} · Source period: {o['period']}")
    with st.expander('Data provenance and limitations'):
        st.write(o['citation']);st.write(o.get('resolution','Station records retain individual provider timestamps.'))
        if o['key']=='mooring':
            st.write(f"{o['empty_rows_excluded']:,} chemistry-empty rows excluded; {o['conflicting_keys_excluded']:,} conflicting station/time/location keys excluded.")
            st.caption('Missing days are not filled. Publication dates differ by station.')
        for src in o['sources']:
            st.write(src['url']);st.code(src['sha256'],language='text')
            st.caption('Retrieved UTC: '+src['retrieved_utc'])
def basemap(region='Global'):
    fig,ax=plt.subplots(figsize=(11,5 if region=='Global' else 6),layout='constrained')
    ax.set_facecolor('#e9f0f5');ax.add_collection(LineCollection(coast(),colors='#465c70',linewidths=.45,zorder=3))
    ax.set_xlim((-180,180) if region=='Global' else (45,80));ax.set_ylim((-90,90) if region=='Global' else (0,30));ax.set_aspect('equal');ax.set_xlabel('Longitude (°E)');ax.set_ylabel('Latitude (°N)');ax.grid(alpha=.15)
    return fig,ax
def show(fig):
    st.pyplot(fig,clear_figure=True);plt.close(fig)
def map_plot(o,depth=0,region='Global'):
    f,ax=basemap(region);d=a.points(o,depth,region);lo,hi,cmap=a.SCALES[o['key']]
    if not d.empty:
        s=ax.scatter(d.lon,d.lat,c=d.value,s=7 if region=='Global' else 24,marker='s',linewidths=0,cmap=cmap,vmin=lo,vmax=hi,zorder=2)
        f.colorbar(s,ax=ax,shrink=.75,label=o['unit'],extend='both')
    ax.set_title(f"{a.NAMES[o['key']]} · {depth} m")
    return f
def download_layer(k):
    path=p.ROOT/'google_earth/coastal_v10n'/k
    if path.exists():st.download_button('Download Google Earth Pro KMZ',path.read_bytes(),path.name,'application/vnd.google-earth.kmz',key='dl_'+k)
def grid(k,select=True):
    o,mode=load(k);provenance(o,mode)
    region=st.selectbox('Map region',['Global','Arabian Sea window (45–80°E, 0–30°N)']) if 'arabian_grid' in o else 'Global'
    region='Global' if region=='Global' else 'Arabian'
    g=o['global_grid'] if region=='Global' else o['arabian_grid']
    z=st.selectbox('Depth (m)',g['depths']) if len(g['depths'])>1 else 0
    d=a.points(o,z,region);s=a.stats(o,z,region)
    c=st.columns(3);c[0].metric('Valid sampled cells',s['cells']);c[1].metric('Median of sampled cells',f"{s['median']:.3g}" if s['median'] is not None else 'No data');c[2].metric('Maximum sampled value',f"{s['max']:.3g}" if s['max'] is not None else 'No data')
    show(map_plot(o,z,region));st.caption('Blank cells are missing or masked; no interpolation across land. Color scale is clipped at legend limits. Median is a sampled-cell statistic, not an area-weighted global mean.')
    st.download_button('Download selected grid CSV',d.to_csv(index=False),f'{k}_{region}_{z}m.csv','text/csv')
    download_layer(k+'.kmz')
    return o
def station_series(field,label):
    o,m=load('mooring');provenance(o,m);d=a.moor_df(o)
    valid=d.dropna(subset=[field]);ids=sorted(valid.station_id.unique())
    if not ids:st.warning('No observations for this parameter.');return None
    sid=st.selectbox('NOAA mooring station',ids)
    s=valid[valid.station_id==sid];daily=a.daily_series(s,field)
    col=st.columns(3);col[0].metric('Valid records',len(s));col[1].metric('Latest reported value',f"{s.iloc[-1][field]:.3f}");col[2].metric('Last observation UTC',s.iloc[-1].time.strftime('%Y-%m-%d'))
    st.line_chart(daily.set_index('time')['mean'],y_label=label)
    f,ax=basemap();last=a.last_stations(d,field);q=ax.scatter(last.longitude,last.latitude,c=last[field],cmap='viridis',s=55,edgecolors='black',linewidths=.4);f.colorbar(q,ax=ax,label=label,shrink=.7);ax.set_title('Last valid observation at each mooring (different times)');show(f)
    st.dataframe(last[['station_id','time','latitude','longitude',field]],hide_index=True)
    st.download_button('Download station daily means CSV',daily.to_csv(index=False),f'{sid}_{field}.csv','text/csv')
    return d
def acidification():
    station_series('pH_sw','pH as reported');st.warning('Spatial differences and short station records alone do not establish an anthropogenic acidification trend. Compare compatible pH scales, seasons and calibrated instruments.')
    st.subheader('Hydrogen-ion activity ratio — educational calculation')
    d=st.columns(2);x=d[0].number_input('Initial pH',7.,9.,8.2,.01);y=d[1].number_input('Final pH',7.,9.,8.1,.01)
    r=a.hydrogen_ratio(x,y);st.metric('Final / initial H⁺ activity',f'{r:.4f}×',f'{(r-1)*100:+.2f}%');st.caption('10^(pH initial − pH final). Assumes the same pH scale; not a forecast.')
    download_layer('station_ph.kmz')
def carbon_dioxide():
    mode=st.radio('Carbon variable',['Mooring seawater pCO₂ (µatm)','Mapped dissolved inorganic carbon (µmol/kg)'])
    if mode.startswith('Mooring'):
        station_series('pCO2_sw','pCO₂ (µatm)');download_layer('station_pco2.kmz')
    else:grid('dic')
    st.caption('pCO₂ is partial pressure; DIC includes CO₂(aq), bicarbonate and carbonate. They are not interchangeable.')
def exchange():
    o,m=load('mooring');provenance(o,m)
    d=a.moor_df(o);paired=d.dropna(subset=['pCO2_sw','pCO2_air']);ids=sorted(paired.station_id.unique())
    if not ids:st.warning('No paired records');return
    sid=st.selectbox('Paired pCO₂ station',ids);x=st.columns(2)
    k=x[0].slider('Assumed transfer velocity k (m/day)',0.,15.,2.,.25)
    k0=x[1].slider('Assumed CO₂ solubility K₀ (mol/m³/atm)',10.,80.,34.,1.)
    q=a.exchange(paired[paired.station_id==sid],k,k0);st.metric('Mean scenario flux (upward positive, mmol/m²/day)',f'{q.flux.mean():.3f}')
    st.line_chart(a.daily_series(q,'delta_uatm').set_index('time')['mean'],y_label='Water − air pCO₂ (µatm)')
    st.line_chart(a.daily_series(q,'flux').set_index('time')['mean'],y_label='Scenario flux (mmol/m²/day)')
    st.caption('F = k × K₀ × (pCO₂ seawater − pCO₂ air) × 0.001. Positive = sea to air; negative = uptake. Uses same-record paired observations and assumed coefficients, not observed or operational net flux.')
    st.download_button('Download scenario CSV',q[['time','pCO2_sw','pCO2_air','delta_uatm','flux']].to_csv(index=False),'exchange_scenario.csv','text/csv')
    download_layer('station_delta_pco2.kmz')
def cycle():
    st.warning('Educational conservative box model. Arbitrary carbon units; not calibrated to Earth inventory or a climate projection.')
    t=st.slider('Time steps',10,365,120);c=st.columns(2)
    u=c[0].slider('Atmosphere → surface fraction',0.,.1,.03,.005)
    v=c[1].slider('Surface → atmosphere fraction',0.,.1,.02,.005)
    w=c[0].slider('Surface → deep export fraction',0.,.1,.025,.005)
    r=c[1].slider('Deep → surface return fraction',0.,.1,.01,.005)
    b=c[0].slider('Deep → sediment burial fraction',0.,.02,.002,.001)
    d=a.carbon_cycle([300,100,1000,0],t,u,v,w,r,b)
    st.line_chart(d);st.metric('Maximum conservation residual',f"{abs(d.sum(axis=1)-1400).max():.2e}")
    st.download_button('Download box-model output',d.to_csv(),'carbon_cycle_scenario.csv','text/csv')
def omz():
    o,m=load('oxygen');provenance(o,m)
    g=o['arabian_grid'];z=st.selectbox('Map depth (m)',g['depths'],index=g['depths'].index(200))
    show(map_plot(o,z,'Arabian'));d=a.points(o,z,'Arabian');threshold=st.slider('User-selected low oxygen threshold (µmol/kg)',5,100,20)
    st.metric('Sampled cells below threshold',int((d.value<threshold).sum()))
    st.caption('This is the Arabian Sea and adjacent waters window. Threshold is exploratory, not a regulatory definition.')
    lon=st.select_slider('North–south transect longitude (°E)',options=g['lon'],value=65.5)
    x,z,y,v=a.transect(o,lon)
    f,ax=plt.subplots(figsize=(10,5),layout='constrained');s=ax.pcolormesh(y,z,v,cmap='cividis',vmin=0,vmax=350,shading='nearest');ax.invert_yaxis();ax.set_xlabel('Latitude (°N)');ax.set_ylabel('Depth (m)');ax.set_title(f'Dissolved oxygen at {x}°E');f.colorbar(s,ax=ax,label='µmol/kg');show(f)
    yy=st.select_slider('Profile latitude (°N)',options=g['lat'],value=15.5)
    y,x,df=a.nearest_profile(o,yy,lon);f,ax=plt.subplots(figsize=(5,5));ax.plot(df.value,df.depth_m,marker='.',ms=2);ax.invert_yaxis();ax.set(xlabel='O₂ (µmol/kg)',ylabel='Depth (m)',title=f'Native grid profile {y}°N, {x}°E');ax.axvline(threshold,color='red',linestyle='--');show(f)
    st.download_button('Download profile CSV',df.to_csv(index=False),'oxygen_profile.csv','text/csv');download_layer('arabian_oxygen.kmz')
def overview():
    k=st.selectbox('Biogeochemistry field',list(a.NAMES),format_func=a.NAMES.get);grid(k)
def integrated():
    st.write('Compare independent datasets without treating different climatological periods as a synchronized coupled model.')
    rows=[]
    for k in (*a.NAMES,'mooring'):
        o,m=load(k);rows.append({'Dataset':k,'Source':m,'Period':o['period'],'Status':o['kind']})
    st.dataframe(rows,hide_index=True)
    st.write('Refresh the time-stamped NOAA mooring records. Fixed historical climatologies do not become current observations.')
    if st.button('Refresh NOAA PMEL observations'):
        try:
            with st.spinner('Retrieving and validating NOAA records…'):
                o=p.refresh_mooring()
                from . import exports
                exports.generate()
            st.success('Validated provider snapshot through '+o['valid_through'])
        except Exception as e:st.warning('Refresh failed; last valid archive remains available. '+str(e))
    path=p.ROOT/'google_earth/coastal_v10n/live_network.kml'
    if path.is_file():st.download_button('Download Google Earth network links',path.read_bytes(),path.name,'application/vnd.google-earth.kml+xml')
    if st.checkbox('Explore an individual field'):overview()
def page(n):
    st.title(TITLE[n])
    st.caption('COASTAL-V1.0N · Scientific research / exploration · CPU-rendered maps')
    if n in LAYERS:grid(LAYERS[n])
    else:{533:overview,534:acidification,536:carbon_dioxide,537:exchange,538:cycle,543:omz,544:integrated}[n]()

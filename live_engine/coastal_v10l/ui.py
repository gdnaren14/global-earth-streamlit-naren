"""Interactive Streamlit UI; all geographic rendering is CPU-based."""
import json,math
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from . import providers as p,analysis as a,exports as e
TITLES={509:'Global Marine Fisheries Monitor',510:'Indian Fisheries Monitor',511:'Karnataka Fisheries Monitor',512:'Ocean Primary Productivity',513:'Potential Fishing Zone Research',514:'Ocean Upwelling Monitor',515:'Marine Food Web Simulation',516:'Coastal Aquaculture Monitor',517:'Marine Fish Habitat Analysis',518:'Ocean Dissolved Oxygen Monitor',519:'Fisheries Historical Statistics',520:'Integrated Marine Fisheries Digital Twin'}
BOX={'global':(-180,180,-90,90),'india':(65,98,4,26),'karnataka':(69,76,11,17)}
@st.cache_data(ttl=600,show_spinner=False)
def loaded(k):return p.load(k)
@st.cache_data(show_spinner=False)
def coast():return json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())['features']
def get(k):
    o,mode=loaded(k);st.caption(f"{mode} • {o['kind']} • source period through {o['valid_through']}")
    with st.expander('Data provenance'): st.json(o['sources'])
    return o
def base(box,title):
    fig,ax=plt.subplots(figsize=(10,5.2),layout='constrained');ax.set_facecolor('#e8f3f7')
    for f in coast():
        g=f['geometry'];lines=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for line in lines:
            v=np.asarray(line)
            if v[:,0].max()<box[0] or v[:,0].min()>box[1] or v[:,1].max()<box[2] or v[:,1].min()>box[3]:continue
            for chunk in np.split(v,np.where(np.abs(np.diff(v[:,0]))>180)[0]+1):
                if len(chunk)>1:ax.plot(chunk[:,0],chunk[:,1],lw=.5,c='#7f97a1',zorder=1)
    ax.set(xlim=box[:2],ylim=box[2:],xlabel='Longitude (°)',ylabel='Latitude (°)',title=title,aspect='equal');ax.grid(alpha=.15)
    return fig,ax
def mapfig(rows,box,title,unit,cmap='viridis',log=False,field='value'):
    d=pd.DataFrame(rows);fig,ax=base(box,title)
    if not d.empty:
        good=d[['lat','lon',field]].notna().all(axis=1);d=d[good]
        if log:d=d[d[field]>0]
        if len(d):
            sc=ax.scatter(d.lon,d.lat,c=d[field],s=8 if len(d)>1500 else 20,cmap=cmap,norm=LogNorm() if log else None,linewidth=0,zorder=2)
            fig.colorbar(sc,ax=ax,shrink=.8,label=unit)
    return fig
def plot(fig):st.pyplot(fig);plt.close(fig)
def mapdata(rows,region,title,unit,cmap='viridis',log=False):
    plot(mapfig(rows,BOX[region],title,unit,cmap,log))
def dl(name):
    path=p.ROOT/'google_earth/coastal_v10l'/name
    if path.is_file():st.download_button('Download Google Earth '+name,path.read_bytes(),file_name=name,mime='application/vnd.google-earth.kmz')
def regional():return st.selectbox('Geographic window',list(BOX),index=2)
def chlregion():return st.selectbox('Chlorophyll window',['global','karnataka'],index=1)
def annual(kind,code=None):
    o=get(kind)
    if not code:
        years=sorted({r['year'] for r in o['rows']},reverse=True);year=st.selectbox('Calendar year',years)
        d=a.stats(o,year);world=d[d.code=='WLD'];n=d[d.code!='WLD'].sort_values('value',ascending=False)
        if len(world):st.metric('World total (all waters)',f"{world.iloc[0].value:,.0f} t")
        st.bar_chart(n.head(15).set_index('country').value);st.dataframe(n[['country','value']],hide_index=True)
        st.caption('Markers use World Bank capital coordinates for country statistics; not catch or farm locations.')
        mapdata(n.to_dict('records'),'global','Country/territory production at capital reference points','tonnes','viridis',True)
    else:
        d=a.trend(o,code);st.line_chart(d.set_index('year').value);st.dataframe(d,hide_index=True)
    return o
def state_data():
    o=get('cmfri');d=pd.DataFrame(o['rows']);return o,d
def page(n):
    st.title(TITLES[n]);st.caption(f'COASTAL-V1.0L · CH{n-400:03d} · Scientific research and educational analysis')
    if n==509:
        o=get('fao_marine');d=pd.DataFrame(o['rows']);st.bar_chart(d.set_index('label').value);st.caption('FAO global marine vs inland capture, 2022, million tonnes; rounded.')
        annual('capture');dl('global_capture_countries.kmz')
    elif n==510:
        h=get('cmfri_headlines');st.line_chart(pd.DataFrame(h['rows']).set_index('year').value);st.caption('Rounded national reported totals (million tonnes); not comparable directly to mainland-only table.')
        o,d=state_data();year=st.selectbox('Exact state table year',[2024,2023]);d=d[d.year==year];st.metric('Published mainland total',f"{o['reported_totals'][str(year)]:,} t")
        st.bar_chart(d.set_index('state').value);st.dataframe(d[['state','value']]);mapdata(d.to_dict('records'),'india','State landing estimates • illustrative coastal anchors','tonnes');st.caption(o['note']);dl('india_marine_landings.kmz')
    elif n==511:
        o,d=state_data();d=d[d.state=='Karnataka'];st.bar_chart(d.set_index('year').value);v=d.set_index('year').value
        st.metric('2024 marine landing estimate',f'{v[2024]:,} t',f'{(v[2024]/v[2023]-1)*100:.1f}% vs 2023')
        h=get('cmfri_headlines');st.metric('2025 Karnataka reported estimate (rounded)',f"{h['karnataka_2025_rounded_tonnes']:,} t");st.caption('2024 and 2023 exact ICAR-CMFRI table values; 2025 rounded separately. No district catch data inferred.')
        q=get('sst');mapdata(q['regions']['karnataka']['rows'],'karnataka','Arabian Sea / Karnataka-region daily SST','°C','turbo')
        st.link_button('Official ICAR-CMFRI landing tables','https://www.cmfri.org.in/annual-data');dl('karnataka_sst.kmz')
    elif n==512:
        region=chlregion();q=get('chl_'+region);d=pd.DataFrame(q['rows']);st.metric('Valid chlorophyll pixels',len(d));st.caption(f"{q['missing_cells']:,} missing of {q['requested_cells']:,} sampled cells (not filled).")
        mapdata(d.to_dict('records'),region,'Chlorophyll-a • satellite retrieval','mg/m³','viridis',True)
        st.subheader('Illustrative uniform-layer carbon-fixation scenario');st.warning('Not observed or calibrated net primary production. Chlorophyll is a pigment proxy; no actual euphotic depth or photosynthesis rate is inferred.')
        rate=st.slider('Assumed carbon fixation (mg C / mg chlorophyll / day)',0.,30.,10.);depth=st.slider('Assumed productive layer depth (m)',1,100,25);light=st.slider('Assumed light factor',0.,1.,0.5)
        d['value']=a.productivity(d.value,rate,depth,light);mapdata(d.to_dict('records'),region,'Scenario only: uniform-layer carbon fixation','mg C/m²/day','plasma',True);dl('global_chlorophyll.kmz' if region=='global' else 'karnataka_chlorophyll.kmz')
    elif n==513:
        st.warning('Research layers only. No PFZ determination, catch prediction, fishing route or safety advice. Use official INCOIS advisory and applicable restrictions.')
        q=get('sst');c=get('chl_karnataka');st.caption(f"SST {q['valid_through']} • chlorophyll {c['valid_through']} • independent grids, no resampling or score fusion.")
        mapdata(q['regions']['karnataka']['rows'],'karnataka','SST','°C','turbo');mapdata(c['rows'],'karnataka','Chlorophyll-a','mg/m³','viridis',True)
        st.link_button('Official INCOIS Potential Fishing Zone advisory','https://incois.gov.in/MarineFisheries/PfzAdvisory.action')
    elif n==514:
        q=get('sst');rows=q['regions']['karnataka']['rows'];fig,ax=base(BOX['karnataka'],'SST contrast sampling windows');d=pd.DataFrame(rows);sc=ax.scatter(d.lon,d.lat,c=d.value,cmap='turbo',s=20);fig.colorbar(sc,ax=ax,label='°C')
        ax.axvspan(70.5,72,alpha=.13,color='navy',label='Offshore window');ax.axvspan(73.5,75,alpha=.15,color='orange',label='Eastward window');ax.legend();plot(fig)
        t=a.upwelling(rows);st.dataframe(t);st.bar_chart(t.set_index('lat_band').contrast_C);st.caption('Positive contrast: offshore water warmer; fixed longitude windows only. Not a confirmed upwelling event; wind stress, currents, mixed layer and bathymetry required. Missing bins remain missing.')
    elif n==515:
        st.warning('Closed four-box synthetic carbon-transfer simulation; arbitrary mass units, not calibrated marine biomass.')
        days=st.slider('Simulation days',1,365,120);growth=st.slider('Nutrient transfer fraction',0.,1.,0.12);grazing=st.slider('Grazing fraction',0.,1.,0.18);predation=st.slider('Predation fraction',0.,1.,0.08);recycle=st.slider('Fish compartment recycling fraction',0.,1.,0.03)
        d=a.foodweb(days,[100,20,10,5],growth,grazing,predation,recycle);st.line_chart(d);st.metric('Maximum mass balance residual',f"{max(abs(d.sum(axis=1)-135)):.2e}");st.download_button('Download simulation CSV',d.to_csv(),file_name='food_web_scenario.csv')
    elif n==516:
        st.caption('Annual aquaculture production covers inland and marine waters; reported national totals do not identify individual farm sites.')
        annual('aquaculture','IND');dl('global_aquaculture_countries.kmz')
        st.subheader('User-provided aquaculture site records');st.caption('CSV format: site,lat,lon,date,production_t (ISO dates; nonnegative tonnes). No site locations supplied by default.')
        f=st.file_uploader('Upload CSV',type=['csv'])
        if f:
            try:
                d=a.import_aqua(f.getvalue());st.dataframe(d);mapdata(d.rename(columns={'production_t':'value'}).to_dict('records'),'global','Uploaded records (not independently verified)','tonnes')
            except Exception as exc:st.error(str(exc))
    elif n==517:
        region=regional();q=get('sst');lo,hi=st.slider('Illustrative temperature band (°C)',-3.,45.,(24.,30.));d=a.thermal_filter(q['regions'][region]['rows'],lo,hi)
        st.metric('Sampled valid SST cells in band',f"{d.in_band.sum()} / {len(d)}");d['value']=d.in_band.astype(int)
        mapdata(d.to_dict('records'),region,'SST-only threshold flags (1 = in band)','binary flag','coolwarm');st.warning('This is an environmental range filter, not a species habitat probability map. Oxygen climatology, salinity, depth, species preferences and observations require independent validation.')
    elif n==518:
        region=regional();o=get('oxygen');depth=st.selectbox('Standard depth (m)',o['depths']);d=pd.DataFrame(o['layers'][f'{region}_{depth}']['rows'])
        unit=st.radio('Display unit',['µmol/kg','mg/L (approx.)'],horizontal=True)
        if unit.startswith('mg'):d['value']=a.oxygen_mass(d.value);st.caption('Approximate conversion at fixed density 1025 kg/m³; not measured site density.')
        mapdata(d.to_dict('records'),region,f'Annual oxygen climatology • {depth} m',unit,'viridis')
        st.caption('1965–2022 objectively analyzed climatology, not real-time or monthly oxygen; global sample 2°, regional native 1°. No aeration or farm-health advice.')
        dl('global_oxygen_surface.kmz')
    elif n==519:
        cap=get('capture');aq=get('aquaculture');codes=sorted(set(cap['countries'])&set(aq['countries']),key=lambda c:cap['countries'][c]['country'])
        code=st.selectbox('Country / aggregate',codes,index=codes.index('IND'),format_func=lambda x:cap['countries'][x]['country'])
        d=a.trend(cap,code).set_index('year').value.rename('Capture all waters').to_frame().join(a.trend(aq,code).set_index('year').value.rename('Aquaculture all waters'),how='outer')
        st.line_chart(d);st.dataframe(d);st.download_button('Download annual time series',d.to_csv(),file_name=code+'_annual_fisheries.csv')
    elif n==520:
        for k in ['capture','aquaculture','cmfri','cmfri_headlines','fao_marine','sst','chl_global','chl_karnataka','oxygen']:
            try:o,mode=loaded(k);st.write(k,mode,o['valid_through'])
            except Exception as exc:st.warning(f'{k}: {exc}')
        try:
            status,_=loaded('refresh_status')
            with st.expander('Last scheduled refresh attempt'):st.json(status['results'])
        except FileNotFoundError:pass
        st.caption('Run the GitHub Actions workflow for unattended updates. Manual refresh makes genuine provider requests and preserves prior snapshots on failure; no API secrets required.')
        provider=st.selectbox('Refresh source',['SST','Global chlorophyll','Karnataka chlorophyll','World Bank capture','World Bank aquaculture'])
        if st.button('Refresh selected source'):
            try:
                with st.spinner('Requesting provider…'):
                    action={'SST':p.refresh_sst,'Global chlorophyll':lambda:p.refresh_chl('global'),'Karnataka chlorophyll':lambda:p.refresh_chl('karnataka'),'World Bank capture':lambda:p.refresh_wb('capture'),'World Bank aquaculture':lambda:p.refresh_wb('aquaculture')}[provider];q=action()
                    loaded.clear();e.generate();st.success('Verified snapshot fetched: '+q['valid_through'])
            except Exception as exc:st.warning('Refresh failed; any previously verified data remain available. '+str(exc))
        st.caption('No combined fisheries safety or stock health score is calculated.')
        path=p.ROOT/'google_earth/coastal_v10l'
        for f in sorted(path.glob('*.kmz')):dl(f.name)
        if (path/'live_network.kml').is_file():st.download_button('Download refreshable Google Earth NetworkLinks',(path/'live_network.kml').read_bytes(),'live_network.kml')
    else:raise ValueError('Unknown coastal fisheries page')

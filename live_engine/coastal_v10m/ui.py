"""CPU geographic charts; historical records and model outputs are explicitly distinguished."""
import json,math
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Rectangle
from matplotlib.colors import LogNorm,Normalize
from . import providers as p,analysis as a,exports as e
TITLES={521:'Global Marine Biodiversity Monitor',522:'Indian Marine Biodiversity',523:'Karnataka Marine Biodiversity',524:'Marine Protected Areas',525:'Coral Reef Biodiversity',526:'Mangrove Ecosystem Monitor',527:'Seagrass Ecosystem Monitor',528:'Marine Mammal Distribution',529:'Sea Turtle Migration Research',530:'Marine Species Distribution',531:'Coastal Conservation Analysis',532:'Integrated Marine Biodiversity Digital Twin'}
BOX={'global':(-180,180,-90,90),'india':(64,99,3,27),'karnataka':(68,77,10,18),'ca':(-125,-116,31,43)}
LABELS={**{k:v for k,v in p.TAXA.items()},'global':'All indexed taxa','india':'India-region all taxa','karnataka':'Karnataka-region all taxa'}
@st.cache_data(ttl=600,show_spinner=False)
def loaded(k):return p.load(k)
@st.cache_data(show_spinner=False)
def coastline():return json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())['features']
def get(k):
    o,where=loaded(k);st.caption(f"{where} · {o['kind']} · source period / query cutoff: {o['valid_through']}")
    with st.expander('Data provenance and source attribution'):
        st.json(o['sources'])
        if 'license' in o:st.write(o['license'])
        if 'contributor_query' in o:
            st.link_button('OBIS matching contributor records',o['contributor_query'])
            st.caption('OBIS (2026), IOC of UNESCO, obis.org. Research/noncommercial use only; review individual source licenses before reuse or publication.')
            if 'contributors' in o:
                c=o['contributors'];st.caption(f"Returned contributor entries: {c['returned_dataset_count']:,}; provider reported: {c['declared_dataset_total']:,}; reported records reconcile. Missing rights statements: {c['missing_rights']}.")
                st.download_button('Download source citations and rights metadata',json.dumps(c,ensure_ascii=False,indent=2).encode(),file_name=k+'_contributors.json',mime='application/json',key='credits_'+k)
    return o
def base(box,title):
    fig,ax=plt.subplots(figsize=(10,5.6),layout='constrained');ax.set_facecolor('#edf5f8')
    for f in coastline():
        g=f['geometry'];ls=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for line in ls:
            v=np.asarray(line)
            if v[:,0].max()<box[0] or v[:,0].min()>box[1] or v[:,1].max()<box[2] or v[:,1].min()>box[3]:continue
            for q in np.split(v,np.where(np.abs(np.diff(v[:,0]))>180)[0]+1):
                if len(q)>1:ax.plot(q[:,0],q[:,1],c='#687b84',lw=.45,zorder=3)
    ax.set(xlim=box[:2],ylim=box[2:],xlabel='Longitude (°)',ylabel='Latitude (°)',title=title,aspect='equal');ax.grid(alpha=.13,zorder=1)
    return fig,ax
def gridfig(rows,box,title):
    fig,ax=base(box,title)
    if rows:
        patches=[Rectangle((r['west'],r['south']),r['east']-r['west'],r['north']-r['south']) for r in rows]
        vals=np.array([r['value'] for r in rows]);norm=LogNorm(vmin=max(1,vals.min()),vmax=max(vals.max(),vals.min()+1));pc=PatchCollection(patches,cmap='viridis',norm=norm,edgecolor='white',linewidth=.16,zorder=2)
        pc.set_array(vals);ax.add_collection(pc);fig.colorbar(pc,ax=ax,label='Indexed occurrence records (log color)',shrink=.8)
    return fig
def pointsfig(rows,box,title,unit,cmap='viridis',vrange=None):
    fig,ax=base(box,title);d=pd.DataFrame(rows)
    if not d.empty:
        d=d.dropna(subset=['lat','lon','value'])
        if len(d):
            s=ax.scatter(d.lon,d.lat,c=d.value,s=18 if len(d)>200 else 36,cmap=cmap,norm=Normalize(*vrange) if vrange else None,linewidth=.25,edgecolors='white',zorder=4);fig.colorbar(s,ax=ax,label=unit,shrink=.8)
    return fig
def cafig(rows):
    fig,ax=base(BOX['ca'],'NOAA California MPA example boundaries (generalized)')
    for r in rows:
        g=r['geometry'];polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        for poly in polys:
            for ring in poly:
                v=np.asarray(ring);ax.plot(v[:,0],v[:,1],c='#1b7791',lw=.65,zorder=4)
    return fig
def plot(fig):st.pyplot(fig);plt.close(fig)
def download_kmz(name):
    f=p.ROOT/'google_earth/coastal_v10m'/name
    if f.is_file():st.download_button('Download '+name,f.read_bytes(),file_name=name,mime='application/vnd.google-earth.kmz')
def gridpanel(key,control=True):
    o=get('obis_'+key);s=o['statistics'];region=key if key in p.WINDOWS else 'global'
    if s:
        cols=st.columns(3);cols[0].metric('Indexed records',f"{s['records']:,}");cols[1].metric('Reported species',f"{s['species']:,}");cols[2].metric('Contributing datasets',f"{s['datasets']:,}")
        st.caption(f"Provider reported observation-year span: {s['yearrange'][0]}–{s['yearrange'][1]}. Species count is indexed taxonomic coverage, not true ecological richness.")
    else:st.metric('Total indexed records in query',f"{o['grid_record_total']:,}")
    st.caption(f"Grid: {o['width_deg']}° × {o['height_deg']}° · {o['suppressed_cells']} cells suppressed (<{o['min_records']} records). No exact animal locations or dates are bundled.")
    threshold=st.selectbox('Minimum record count shown',[10,100,1000,10000],key='grid_threshold_'+key) if control else 10
    d=a.grid_stats(o,threshold);plot(gridfig(d['rows'],BOX[region],o['taxon']+' · historical record coverage'))
    st.caption(f"Displayed cells: {d['cells']:,}; displayed record sum: {d['records']:,}. Counts reflect sampling and reporting intensity; blank cells are not proof of absence.")
    if region!='global':st.caption('Rectangular regional query, not political boundaries, state territorial waters or EEZ. Cells can extend beyond the query window.')
    return o
def mpa_history(o,code):
    d=a.coverage_history(o,code)
    if len(d):st.line_chart(d.set_index('year').value);st.dataframe(d[['year','value']],hide_index=True)
    else:st.info('No published value for this selection.')
def page(n):
    st.title(TITLES[n]);st.caption(f'COASTAL-V1.0M · CH{n-400:03d} · Biodiversity research')
    if n in (521,522,523):
        reg={521:'global',522:'india',523:'karnataka'}[n];gridpanel(reg);download_kmz('biodiversity_'+reg+'.kmz')
        if n==522:
            o=get('mpa_coverage');d=a.coverage_history(o,'IND')
            if len(d):st.metric('India reported marine-protection indicator',f"{d.iloc[-1].value:g}%",help=f"World Bank WDI {int(d.iloc[-1].year)}; territorial waters indicator, not an official boundary inventory.")
            st.link_button('Protected Planet India profile','https://www.protectedplanet.net/en/country/IND')
        if n==523:
            o=get('fsi_karnataka');d=pd.DataFrame(o['rows']);st.subheader('Forest Survey of India mangrove area by district');st.bar_chart(d.set_index('name')[['area_2021_km2','area_2023_km2']]);st.caption('Reported mangrove forest area, not all marine biodiversity or legal marine protected-area coverage.')
    elif n==524:
        mode=st.selectbox('Protected area view',['Global country indicators','US inventory reference sites','California boundary example'])
        if mode=='Global country indicators':
            o=get('mpa_coverage');year=st.selectbox('Indicator year',sorted({x['year'] for x in o['rows']},reverse=True));d=a.coverage_year(o,year);world=d[d.code=='WLD']
            if len(world):st.metric('World provider aggregate',f"{world.iloc[0].value:g}%")
            d=d[d.code!='WLD'];plot(pointsfig(d.to_dict('records'),BOX['global'],'Marine-protection indicators at country reference points','%','viridis',(0,100)));st.dataframe(d[['country','value']].sort_values('value',ascending=False),hide_index=True);st.caption('Capital/reference coordinates identify reporting countries only; not actual MPA locations or marine boundary footprints.')
            download_kmz('marine_protected_coverage.kmz')
        elif mode=='US inventory reference sites':
            o=get('us_mpa');d=pd.DataFrame(o['rows']);states=['All']+sorted(d.state.unique());s=st.selectbox('State or territory',states)
            if s!='All':d=d[d.state==s]
            plot(pointsfig(d.to_dict('records'),BOX['global'],'NOAA MPA inventory reference sites','marine area (km²)'));st.dataframe(d[['name','state','category','value']],hide_index=True);st.caption('US inventory 2023 subset as served by provider; area values can overlap and must not be summed. Not navigation.')
            download_kmz('us_mpa_sites.kmz')
        else:
            o=get('ca_mpa');st.metric('Boundary features',len(o['rows']));plot(cafig(o['rows']));st.dataframe(pd.DataFrame(o['rows'])[['name','category','value']],hide_index=True);st.warning('Simplified, repaired source boundaries for visualization only; verify legal boundaries with the responsible authority. Not an India or global polygon inventory.')
            download_kmz('california_mpa_boundaries.kmz')
        st.link_button('Protected Planet official data and map','https://www.protectedplanet.net/')
    elif n==525:
        gridpanel('coral',False);download_kmz('coral_occurrence_grid.kmz')
        o=get('reef_stations');d=pd.DataFrame(o['rows']);st.subheader('NOAA regional coral heat stress');st.bar_chart(d.stress.value_counts());d['value']=d.stress_code
        plot(pointsfig(d.to_dict('records'),BOX['global'],'Coral Reef Watch regional virtual stations','category code','plasma',(0,7)));st.dataframe(d[['name','stress','date']],hide_index=True);st.caption('NOAA satellite thermal-stress categories, not confirmed bleaching, reef condition or live coral species counts. Station positions are regional representative markers.')
        download_kmz('coral_heat_stress.kmz')
    elif n==526:
        o=get('gmw_history');c=st.selectbox('Country / territory',sorted({r['code'] for r in o['rows']}),index=sorted({r['code'] for r in o['rows']}).index('IND'))
        d=a.mangrove_trend(o,c);st.line_chart(d.set_index('year').area_km2);st.dataframe(d[['year','area_km2','ci_low_km2','ci_high_km2']],hide_index=True)
        q=get('gmw_v4');t=pd.DataFrame(q['rows']).sort_values('area_km2',ascending=False);st.bar_chart(t.head(20).set_index('name').area_km2);st.caption('v4 remapped 2020 baseline shown separately; v3 and v4 are not comparable as annual change.')
        k=get('fsi_karnataka');st.dataframe(pd.DataFrame(k['rows'])[['name','area_2021_km2','area_2023_km2']],hide_index=True)
        download_kmz('mangrove_country_extent.kmz')
    elif n==527:
        k=st.selectbox('Representative seagrass taxon',['seagrass_zoster','seagrass_cym','seagrass_pos','seagrass_hal'],format_func=lambda k:LABELS[k]);gridpanel(k,False)
        st.warning('Selected taxonomic groups only; records do not establish bed boundaries, habitat extent, biomass or restoration potential.')
        st.link_button('UNEP-WCMC global seagrass dataset','https://resources.unep-wcmc.org/products/aaa46cd3d3d640b2916b8f0a0ffe07cb');download_kmz('seagrass_occurrence_grids.kmz')
    elif n==528:
        gridpanel('cetacea',False);st.caption('Cetacea only (whales, dolphins and porpoises), not all marine mammals. Broad historical aggregation only; no individual IDs or live tracks.');download_kmz('cetacean_occurrence_grid.kmz')
    elif n==529:
        gridpanel('turtle',False);o=get('turtle_decades');d=a.plot_decades(o);st.bar_chart(d.set_index('decade').value)
        st.warning('Decadal indexed records describe reporting, not abundance or migration paths. No nesting, route or individual tracking coordinates. The final decade is a partial 2020-only reporting bin.')
        download_kmz('sea_turtle_occurrence_grid.kmz')
    elif n==530:
        k=st.selectbox('Broad taxonomic group',['fish','coral','cetacea','turtle','seagrass_zoster','seagrass_cym','seagrass_pos','seagrass_hal'],format_func=lambda k:LABELS[k]);gridpanel(k,False)
        st.caption('Group distributions of historical reporting only. No species-specific location finder, inferred range or habitat suitability map.')
        if k=='fish':download_kmz('fish_occurrence_grid.kmz')
    elif n==531:
        o=get('mpa_coverage');codes=sorted({r['code'] for r in o['rows']});c=st.selectbox('Country or aggregate',codes,index=codes.index('IND'),format_func=lambda c:o['countries'][c]['country']);mpa_history(o,c)
        st.subheader('Hypothetical area accounting (not a location or policy recommendation)')
        d=st.number_input('Illustrative planning domain (km²)',min_value=1.,value=1000.);b=st.number_input('Currently protected (km²)',min_value=0.,value=150.);q=st.number_input('Proposed area (km²)',min_value=0.,value=200.);ov=st.number_input('Overlap with existing area (km²)',min_value=0.,value=50.)
        try:
            s=a.coverage_scenario(d,b,q,ov);cols=st.columns(3);cols[0].metric('Before',f"{s['before_pct']:.2f}%");cols[1].metric('After (hypothetical)',f"{s['after_pct']:.2f}%");cols[2].metric('Additional area',f"{s['additional_area']:g} km²")
        except ValueError as ex:st.warning(str(ex))
        st.caption('The area calculation uses only entered assumptions; not combined with World Bank’s different denominator, biodiversity counts or legal area. No conservation-priority score inferred.')
    elif n==532:
        keys=['obis_'+k for k in p.GRID_KEYS]+['turtle_decades','mpa_coverage','us_mpa','ca_mpa','reef_stations','gmw_history','gmw_v4','fsi_karnataka']
        for k in keys:
            try:o,mode=loaded(k);st.write(k,mode,o['valid_through'])
            except Exception as exc:st.warning(f'{k}: {exc}')
        st.caption('OBIS refreshes the fixed pre-2021 historical window (backfill/revision, not live wildlife). WDI is annual. NOAA heat stress refreshes separately. No live animals or unified risk score.')
        try:
            status,_=loaded('refresh_status')
            with st.expander('Last scheduled refresh attempt'):st.json(status['results'])
        except FileNotFoundError:pass
        options={'Marine protection indicator':p.refresh_mpa,'NOAA coral heat stress':p.refresh_reef,'Global historical OBIS':lambda:p.refresh_grid('global'),'India historical OBIS':lambda:p.refresh_grid('india'),'Karnataka historical OBIS':lambda:p.refresh_grid('karnataka')}
        selected=st.selectbox('Provider refresh',list(options))
        if st.button('Refresh selected provider'):
            try:
                with st.spinner('Fetching validated snapshot…'):o=options[selected]();loaded.clear();e.generate()
                st.success('Snapshot verified, source period '+o['valid_through'])
            except Exception as exc:st.warning('Refresh failed; prior validated snapshot retained. '+str(exc))
        for f in sorted((p.ROOT/'google_earth/coastal_v10m').glob('*.kmz')):download_kmz(f.name)
        f=p.ROOT/'google_earth/coastal_v10m/live_network.kml'
        if f.is_file():st.download_button('Download refreshable NetworkLinks',f.read_bytes(),'live_network.kml')
    else:raise ValueError('Unknown biodiversity page')

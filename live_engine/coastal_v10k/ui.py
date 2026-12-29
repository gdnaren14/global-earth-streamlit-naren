"""Interactive CPU-rendered maps, no browser WebGL. Source categories remain separate."""
import json,io,math
from datetime import datetime,timezone
import numpy as np,pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm,Normalize
from . import providers as p,analysis as a,exports as e
TITLES={497:'Global Marine Pollution Monitor',498:'Indian Coastal Pollution Monitor',499:'Karnataka Coastal Pollution Monitor',500:'Marine Plastic Distribution',501:'Microplastic Research',502:'Satellite Oil Spill Screening',503:'Oil Spill Drift Simulation',504:'River-to-Ocean Pollutant Transport',505:'Coastal Waste Monitoring',506:'Industrial Discharge Data Analysis',507:'Marine Pollution Historical Timeline',508:'Integrated Marine Pollution Digital Twin'}
@st.cache_data(ttl=600,show_spinner=False)
def loaded(k):return p.load(k)
@st.cache_data(show_spinner=False)
def coast():return json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())['features']
def get(k,provenance=True):
    o,where=loaded(k);st.caption(f"{where} • {o['kind']} • source data through {o['valid_through']}")
    if provenance:
        with st.expander('Source and acquisition provenance'):st.json(o['sources'])
    return o
def plot(fig):
    st.pyplot(fig);plt.close(fig)
def base(box,title):
    fig,ax=plt.subplots(figsize=(10,5.6),layout='constrained');ax.set_facecolor('#e8f2f5')
    for f in coast():
        g=f['geometry'];seq=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for line in seq:
            v=np.asarray(line)
            if v[:,0].max()<box[0] or v[:,0].min()>box[1] or v[:,1].max()<box[2] or v[:,1].min()>box[3]:continue
            for s in np.split(v,np.where(np.abs(np.diff(v[:,0]))>180)[0]+1):
                if len(s)>1:ax.plot(s[:,0],s[:,1],c='#758998',lw=.48,zorder=1)
    ax.set(xlim=box[:2],ylim=box[2:],xlabel='Longitude (°)',ylabel='Latitude (°)',title=title,aspect='equal');ax.grid(alpha=.16)
    return fig,ax
def scatter(d,box,title,field=None,unit='',color='viridis',size=15):
    fig,ax=base(box,title)
    if len(d):
        if field:
            z=d[d[field].notna()].copy();v=z[field].to_numpy(float);good=v>0
            # log1p allows measured zeros without fabricating a positive pseudocount.
            sc=ax.scatter(z.lon,z.lat,c=np.log1p(v),cmap=color,s=size,linewidth=0,zorder=2)
            cb=fig.colorbar(sc,ax=ax,shrink=.82,label='ln(1 + value in '+unit+')')
            missing=d[d[field].isna()];ax.scatter(missing.lon,missing.lat,c='#8597a2',s=size*.7,marker='x',label='Numeric value missing',zorder=2)
            if len(missing):ax.legend()
        else:ax.scatter(d.lon,d.lat,c='#167e95',s=size,alpha=.75,linewidth=0,zorder=2)
    else:ax.text(.5,.5,'No archived records in selected subset',transform=ax.transAxes,ha='center',va='center',fontsize=10)
    plot(fig)
def downloads(d,key,desc,field=None,unit=''):
    if d.empty:return
    st.download_button('Download CSV',d.to_csv(index=False).encode(),key+'.csv','text/csv',key=key+'csv')
    if {'lat','lon'}.issubset(d.columns):
        b=d.astype(object).where(d.notna(),None)
        st.download_button('Download Google Earth KMZ',e.points(key,desc,b.to_dict('records'),field,unit),key+'.kmz','application/vnd.google-earth.kmz',key=key+'kmz')
def region_select(default='Global'):
    return st.selectbox('Study window',list(p.REGIONS),index=list(p.REGIONS).index(default))
def region_note(r):
    if r!='Global':st.caption('Geographic rectangle only, not administrative boundaries or territorial waters. Includes neighboring land/waters. No independent marine mask.')
def cwqi_view(d,year='2023-24',key='cwqi',karnataka=False):
    q=d[d.year==year].copy()
    if karnataka:q=q[q.state=='Karnataka']
    st.caption('Official NCCR/MoSPI composite CWQI scores. Monitoring coverage changed between periods. Not measured contaminant concentration, not an indication of bathing-water safety. Blank cells mean unavailable.')
    st.dataframe(q,hide_index=True)
    if not q.empty:
        st.bar_chart(q.set_index('state')[['shore','nearshore','offshore']])
        downloads(q,key,'Official historical CWQI table, no invented state marker locations')
def global_view():
    m=get('microplastics');d=a.frame(m);r=get('river_plastic');z=a.frame(r)
    c=st.columns(3);c[0].metric('NOAA archived sample records',len(d));c[1].metric('Numeric microplastic measurements',int(d.value.notna().sum()));c[2].metric('Published modeled river outfalls',len(z))
    st.subheader('Where observations have been archived');scatter(d,p.REGIONS['Global'],'NOAA sample location coverage • all media, mixed units',size=9)
    st.dataframe(d.groupby(['medium','unit'],dropna=False).value.agg(records='size',numeric_records='count').reset_index(),hide_index=True)
    st.subheader('Modeled macroplastic river emissions');st.metric('Sum of source model points',f"{z.tonnes_per_year.sum():,.0f} t/year");scatter(a.ranked_rivers(z,2000),p.REGIONS['Global'],'Highest 2,000 modeled river outfalls (2021 study)','tonnes_per_year','t/year',color='magma')
    st.caption('The microplastic archive and riverine macroplastic model are not interchangeable; no combined pollution score.')
def india():
    o=get('country_plastic');d=a.frame(o);v=d[d.code=='IND'];st.metric('India national modeled emissions (2019)',f"{v.tonnes_per_year.iloc[0]:,} t/year")
    st.caption('Meijer et al. via OWID; model estimate, not an observed Indian discharge total.')
    r=get('river_plastic');z=a.region(a.frame(r),'India-region window');st.metric('Modeled outfalls in study window',len(z));region_note('India-region window')
    scatter(z,p.REGIONS['India-region window'],'Riverine plastic model • India-region window','tonnes_per_year','t/year',color='magma');downloads(z,'india_region_river_model','Modeled emissions, rectangular window, not national sum','tonnes_per_year','t/year')
    m=get('microplastics');q=a.region(a.frame(m),'India-region window');st.metric('NOAA archive records in the rectangle',len(q));scatter(q,p.REGIONS['India-region window'],'Archived microplastic location coverage, units mixed',size=18)
    d=a.frame(get('cwqi'));year=st.selectbox('Official CWQI period',['2023-24','2022-23']);cwqi_view(d,year,'india_cwqi')
def karnataka():
    o=get('cwqi');d=a.frame(o);q=d[(d.year=='2023-24')&(d.state=='Karnataka')].iloc[0];c=st.columns(3);c[0].metric('Shore CWQI',int(q.shore));c[1].metric('Nearshore CWQI',int(q.nearshore));c[2].metric('Offshore CWQI',int(q.offshore))
    cwqi_view(d,'2023-24','karnataka_cwqi',True)
    st.subheader('Change in published index');st.line_chart(d[d.state=='Karnataka'].sort_values('year').set_index('year')[['shore','nearshore','offshore']])
    r=get('river_plastic');z=a.region(a.frame(r),'Karnataka-region window');region_note('Karnataka-region window');st.metric('Modeled outfalls in region window',len(z));scatter(z,p.REGIONS['Karnataka-region window'],'Modeled outfall locations • contains adjacent state areas','tonnes_per_year','t/year',size=35,color='magma');downloads(z,'karnataka_region_plastic_model','Historical model, not measured discharge or Karnataka state total','tonnes_per_year','t/year')
    m=get('microplastics');q=a.region(a.frame(m),'Karnataka-region window');st.metric('NOAA microplastic archive records in window',len(q))
    if q.empty:st.warning('No archived NOAA samples in this study rectangle. This is a data gap, not zero plastic or clean water.')
    else:scatter(q,p.REGIONS['Karnataka-region window'],'NOAA archived locations; mixed sample methods')
    st.markdown('[NCCR marine litter research](https://nccr.gov.in/?q=activities/marine-litter-micro-plastics) · [CPCB NWMP data](https://cpcb.nic.in/nwmp-data/)')
def plastics():
    o=get('river_plastic');d=a.frame(o);reg=region_select();region_note(reg);q=a.region(d,reg)
    top=st.slider('Maximum plotted modeled outfalls',50,5000,2000,50)
    z=a.ranked_rivers(q,top);c=st.columns(3);c[0].metric('Model points in selected window',len(q));c[1].metric('Sum of all selected model estimates',f'{q.tonnes_per_year.sum():,.0f} t/year');c[2].metric('Plotted points',len(z))
    scatter(z,p.REGIONS[reg],'Modeled floating macroplastic emissions • selected highest points','tonnes_per_year','t/year',color='magma',size=19)
    st.caption('This is the published mid-point model (not a current concentration map). Source includes zero-valued estimates. Table contains original modeled outfall points; model IDs are positional export IDs, not named rivers.')
    st.dataframe(z,hide_index=True);downloads(z,'river_plastic_selected','Published model; not actual or live discharge','tonnes_per_year','t/year')
    d=a.frame(get('country_plastic'));st.dataframe(d.sort_values('tonnes_per_year',ascending=False),hide_index=True);downloads(d,'national_plastic_2019','Country and regional model estimates: do not sum together')
def micro_controls(d,default='Global'):
    reg=region_select(default);region_note(reg);medium=st.selectbox('Marine setting',sorted(d.medium.unique()),index=sorted(d.medium.unique()).index('Ocean water'))
    z=d[d.medium==medium];unit=st.selectbox('Source unit',sorted(z.unit.unique()));z=z[z.unit==unit]
    methods=sorted(x for x in z.method.dropna().unique() if x);method=st.selectbox('Sampling method',['All methods']+methods)
    years=st.slider('Sample years',int(d.date.str[:4].min()),int(d.date.str[:4].max()),(int(d.date.str[:4].min()),int(d.date.str[:4].max())))
    q=a.micro_filter(d,medium,unit,None if method=='All methods' else method,years,reg)
    if method=='All methods':st.caption('Same medium and unit but differing collection methods may not be scientifically comparable. Use a single method for exploratory statistics.')
    return q,reg,unit,method
def micro():
    o=get('microplastics');d=a.frame(o);q,reg,unit,method=micro_controls(d)
    c=st.columns(2);c[0].metric('Archived sample records',len(q));c[1].metric('Numeric measurements',int(q.value.notna().sum()))
    if method!='All methods' and q.value.notna().any():st.metric('Sample median (not area average)',f'{q.value.median():.4g} {unit}')
    scatter(q,p.REGIONS[reg],'Archived microplastic records • chosen medium/units','value' if q.value.notna().any() else None,unit,size=12)
    if q.empty:st.info('No matching records. No inference of absence.')
    st.dataframe(q,hide_index=True);downloads(q,'microplastics_selected','NOAA NCEI archived samples; selected medium/units; consult individual study references.','value',unit)
def sar():
    o=get('sar_catalogue');d=o['rows'];st.metric('Scene metadata records',len(d));st.caption('Public Copernicus catalogue GRDH scene metadata in a rolling regional window. A footprint is not an oil slick. No Sentinel-1 raster or authentication secret is bundled.')
    fig,ax=base(p.REGIONS['Karnataka-region window'],'Sentinel-1 scene coverage • no detections')
    for r in d:
        g=r['geometry'];polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        for rings in polys:
            for ring in rings:
                v=np.asarray(ring);ax.plot(v[:,0],v[:,1],c='#d17b28',lw=.9,alpha=.6)
    plot(fig);st.dataframe(pd.DataFrame([{k:v for k,v in r.items() if k!='geometry'} for r in d]),hide_index=True)
    st.download_button('Download scene footprints KMZ',e.scenes(d),'sentinel1_scene_footprints.kmz','application/vnd.google-earth.kmz')
    st.markdown('[Copernicus Browser](https://browser.dataspace.copernicus.eu/) · [Catalogue APIs](https://dataspace.copernicus.eu/analyse/apis/catalogue-apis)')
    st.subheader('User-supplied calibrated single-scene SAR screening')
    st.caption('Upload lat, lon, calibrated sigma0 in dB, and independently validated binary water mask (1 water). Same scene and polarization. Candidate threshold relative to water-cell median. Low wind, rain, biogenic films, incidence angle and processing artifacts can also cause dark areas. No oil classifier or operational spill detection.')
    st.download_button('CSV template',(p.DATA/'sar_screen_template.csv').read_bytes(),'sar_screen_template.csv','text/csv')
    drop=st.slider('Contrast below water median (dB)',1.,20.,5.,.5);scene=st.text_input('Source scene / calibration and polarization reference');up=st.file_uploader('Calibrated SAR grid CSV',type='csv',key='sar_csv')
    if up:
        if not scene.strip():st.warning('Provide scene/calibration provenance before processing.');return
        try:q,m=a.sar_screen(up.getvalue(),drop)
        except (ValueError,KeyError) as exc:st.warning(str(exc));return
        q['scene_reference']=scene;st.metric('Water cells screened as low-backscatter',int(q.candidate.sum()));st.caption(f'Water median = {m:.2f} dB. Candidate flag is not an oil classification.')
        if q.candidate.any():scatter(q[q.candidate],p.REGIONS['Global'],'User-input low-backscatter candidate locations, NOT spill detections',size=18)
        st.dataframe(q,hide_index=True);downloads(q,'sar_low_backscatter_candidates','User-supplied calibrated data; threshold candidates, not oil spills')
def drift():
    st.warning('Hypothetical research only. Uniform prescribed current and windage; no tides, calibrated oil properties, turbulent spreading, beaching, land collision, weathering, or operational forecast. Start point is illustrative and not a reported incident.')
    col=st.columns(2)
    lat=col[0].number_input('Hypothetical release latitude',-80.,80.,13.0,.1);lon=col[1].number_input('Hypothetical release longitude',-180.,180.,73.5,.1)
    ue=col[0].number_input('Current east component (m/s)',-5.,5.,0.10,.05);vn=col[1].number_input('Current north component (m/s)',-5.,5.,0.04,.05)
    we=col[0].number_input('Wind east component (m/s)',-40.,40.,2.0,.5);wn=col[1].number_input('Wind north component (m/s)',-40.,40.,1.0,.5)
    w=st.slider('Assumed windage (%)',0.,10.,3.,.5)/100;h=st.slider('Scenario duration (hours)',1,72,24);q=a.drift(lat,lon,ue,vn,we,wn,w,h)
    st.metric('Accumulated path length (km)',f'{q.step_path_km.iloc[-1]:.2f}')
    # For dateline crossing show globe bounds and split the drawn path.
    if q.lon.max()-q.lon.min()>180:box=(-180,180,max(-90,q.lat.min()-2),min(90,q.lat.max()+2))
    else:box=(max(-180,q.lon.min()-1),min(180,q.lon.max()+1),max(-90,q.lat.min()-1),min(90,q.lat.max()+1))
    fig,ax=base(box,'HYPOTHETICAL trajectory • uniform prescribed velocities')
    arr=q[['lon','lat']].to_numpy()
    for s in np.split(arr,np.where(abs(np.diff(arr[:,0]))>180)[0]+1):
        ax.plot(s[:,0],s[:,1],'-o',ms=2,c='#cd6029')
    ax.scatter([lon],[lat],marker='*',s=95,color='#172e51',label='Hypothetical start');ax.legend();plot(fig)
    st.dataframe(q,hide_index=True);st.download_button('Download scenario CSV',q.to_csv(index=False).encode(),'hypothetical_drift.csv','text/csv');st.download_button('Download hypothetical path KMZ',e.drift_path(q.to_dict('records')),'hypothetical_drift.kmz','application/vnd.google-earth.kmz')
def river_transport():
    st.info('Idealized steady tracer mass balance. User-defined inputs, no measured river pollution, no hydrodynamic routing. Loads are concentration × simultaneous flow, not plastic flux estimates.')
    c=st.columns(2);q=c[0].number_input('River flow (m³/s)',0.,100000.,100.,1.);v=c[1].number_input('Tracer concentration (mg/L)',0.,10000.,1.,.1)
    t=c[0].number_input('Travel time (h)',0.,1000.,24.,1.);hl=c[1].number_input('Assumed half-life (h)',.1,10000.,48.,1.);ret=st.slider('Assumed retained fraction (%)',0,100,20)/100
    x=a.transport(q,v,t,hl,ret);st.metric('Idealized delivered tracer load',f"{x['delivered_kg_day']:,.3f} kg/day")
    st.bar_chart(pd.DataFrame({'mass balance component':['Retained','Decayed','Delivered'],'kg/day':[x['retained_kg_day'],x['decayed_kg_day'],x['delivered_kg_day']]}).set_index('mass balance component'))
    st.code('Load (kg/day) = 86.4 × Q (m³/s) × C (mg/L)\nDelivered = Load × (1 − retention) × 2^(−travel_time / half_life)',language='text')
    downloads(pd.DataFrame([x]),'idealized_tracer_mass_balance','No observed pollution or geographically assigned tracer load')
    r=get('river_plastic');d=a.region(a.frame(r),'Karnataka-region window');st.caption('Separate published plastic emissions model, not an input to the tracer calculation.');scatter(d,p.REGIONS['Karnataka-region window'],'Modeled river outfalls, separate source','tonnes_per_year','t/year',color='magma')
def waste():
    o=get('ospar_beach_litter');d=a.frame(o);st.metric('OSPAR surveyed sites (2018–2020)',len(d));scatter(d,(-30,35,35,73),'North-East Atlantic survey sites • median total beach litter','median_total_count','items',color='magma',size=26);st.dataframe(d,hide_index=True);downloads(d,'ospar_beach_litter','OSPAR historic median total beach litter counts, 2018–2020; regional coverage only','median_total_count','items')
    st.markdown('[NOAA MDMAP shoreline survey export](https://mdmap.orr.noaa.gov/) · [NCCR India marine litter](https://nccr.gov.in/?q=activities/marine-litter-micro-plastics)')
    st.caption('Upload your standardized local survey after mapping provider columns to the template. Survey ID may repeat across distinct categories, with consistent transect length/time/location. Counts are not mass.')
    st.download_button('Beach survey template',(p.DATA/'beach_survey_template.csv').read_bytes(),'beach_survey_template.csv','text/csv')
    up=st.file_uploader('User beach survey CSV',type='csv',key='beach_csv')
    if up:
        try:q=a.beach_csv(up.getvalue())
        except (ValueError,KeyError) as exc:st.warning(str(exc));return
        z=q.groupby('survey_id',as_index=False).agg(lat=('lat','first'),lon=('lon','first'),items_per_100m=('items_per_100m','sum'),time_utc=('time_utc','first'));st.metric('User-provided surveys',len(z));st.dataframe(q,hide_index=True);downloads(z,'user_beach_surveys','User supplied survey counts standardized by reported transect length','items_per_100m','items/100 m')
def discharge():
    st.info('No verified live industrial outfall feed is bundled. No facility locations, pollutant releases or exceedances are inferred. Upload authorized calibrated measurements and simultaneous flow. Do not name a facility based on nearby samples.')
    st.markdown('[CPCB National Water Quality Monitoring](https://cpcb.nic.in/nwmp-data/) · [National Water Data Portal](https://nwdp.nwic.gov.in/) · [Karnataka State Pollution Control Board](https://kspcb.karnataka.gov.in/)')
    st.download_button('Download sample schema (no measurements)',(p.DATA/'discharge_template.csv').read_bytes(),'discharge_template.csv','text/csv')
    up=st.file_uploader('Authorized discharge measurements CSV',type='csv',key='discharge_csv')
    if up:
        try:q=a.discharge_csv(up.getvalue())
        except (ValueError,KeyError) as exc:st.warning(str(exc));return
        analyte=st.selectbox('Analyte',sorted(q.analyte.unique()));d=q[q.analyte==analyte]
        st.metric('User-provided sample records',len(d));scatter(d,p.REGIONS['Global'],'User supplied instantaneous load scaling • '+analyte,'instantaneous_load_kg_day','kg/day');st.dataframe(d,hide_index=True);downloads(d,'user_discharge_loads','User supplied records, instantaneous concentration × flow scaling, not daily integrated discharge or regulatory compliance','instantaneous_load_kg_day','kg/day')
    else:st.caption('Required: sample time, location, analyte, mg/L concentration, m³/s flow and source. Daily-scaled load = 86.4 × C × Q.')
def timeline():
    o=get('microplastics');d=a.frame(o);q,reg,unit,method=micro_controls(d);t=a.count_timeline(q)
    st.caption('Record count measures archive sampling, not ocean abundance or pollution trend. Multiple methods, mesh sizes and sample locations are not a standardized temporal survey.')
    if not t.empty:
        st.bar_chart(t.set_index('year')[['records','numeric_records']])
        if method!='All methods' and t['median'].notna().any():st.line_chart(t.set_index('year')['median'])
        st.dataframe(t,hide_index=True);downloads(t,'microplastic_archive_timeline','Coverage and sample summaries; not temporal pollution trend')
    else:st.info('No archive records in selected subset.')
    d=a.frame(get('cwqi'));state=st.selectbox('Official CWQI state/UT',sorted(d.state.unique()),index=sorted(d.state.unique()).index('Karnataka'));st.line_chart(d[d.state==state].sort_values('year').set_index('year')[['shore','nearshore','offshore']]);st.caption('CWQI periods have differing monitored location counts; compare reported index, not a controlled site trend.')
def integrated():
    st.caption('Six separate provider datasets. No composite risk index or real-time pollution alert. Archive access date is not observation date.')
    keys=['microplastics','river_plastic','country_plastic','cwqi','ospar_beach_litter','sar_catalogue'];rs=[]
    for k in keys:
        o,label=loaded(k);rs.append({'source':k,'rows':len(o['rows']),'valid_through':o['valid_through'],'storage':label})
    st.dataframe(pd.DataFrame(rs),hide_index=True)
    try:o,label=p.load('refresh_status');st.subheader('Last scheduled update attempt');st.json(o)
    except FileNotFoundError:st.caption('No published workflow status yet. Initial verified provider archives are available.')
    st.markdown('[GitHub Actions refresh](https://github.com/gdnaren14/global-earth-streamlit-naren/actions)')
    if st.button('Refresh Copernicus scene catalogue now'):
        try:
            o=p.refresh_sar();loaded.clear();st.success(f'Validated {len(o["rows"])} scene metadata records. No pollution detection.')
        except Exception as exc:st.warning('Refresh failed; verified archive retained. '+str(exc))
    st.markdown('**Research workflow:** compare record coverage → select one sample method and unit → inspect model estimates independently → use confirmed source measurements for load calculations → export geographically justified overlays.')
    st.caption('NOAA archive refresh checks for records; it does not retrieve present-day concentration at arbitrary locations. Sentinel catalogue metadata does not confirm spills. No automatic lab or discharge feed.')
def page(n):
    st.title(TITLES[n]);st.caption('COASTAL-V1.0K · Marine pollution and plastic research')
    try:{497:global_view,498:india,499:karnataka,500:plastics,501:micro,502:sar,503:drift,504:river_transport,505:waste,506:discharge,507:timeline,508:integrated}[n]()
    except (FileNotFoundError,ValueError,KeyError,OSError) as exc:st.error(f'Dataset or input unavailable: {exc}. Check source inventory and refresh status.')

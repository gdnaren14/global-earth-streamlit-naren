"""Interactive Streamlit CPU maps and historical climate analyses."""
import json,math
from pathlib import Path
import numpy as np,pandas as pd,streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import BoundaryNorm,ListedColormap,TwoSlopeNorm
from . import providers as p,analysis as a
TITLE={545:'Global Marine Heatwave Monitor',546:'Sea Surface Temperature Anomaly',547:'Marine Heatwave Intensity',548:'Marine Heatwave Duration',549:'El Niño Monitoring',550:'La Niña Monitoring',551:'ENSO Historical Timeline',552:'Indian Ocean Dipole',553:'Arabian Sea Temperature Anomaly',554:'Bay of Bengal Temperature Anomaly',555:'Ocean Climate and Monsoon Correlation',556:'Integrated Ocean Climate Digital Twin'}
LABEL={'event':'CRW standard event status','category':'CRW daily thermal anomaly category','duration':'CRW standard event duration (days)','uncertainty':'CRW uncertainty period (days)','sst':'OISST SST (°C)','anomaly':'OISST anomaly (°C)'}
CAT_COLORS=['#c4d6e0','#f3c54c','#f08e39','#d94d3a','#a42d52','#5d2677']
EVENT_COLORS=['#c4d6e0','#d4563c','#ad83c8','#e9ba4c']
@st.cache_data(show_spinner=False)
def cached(path,mtime):return p.read(Path(path))
def load(key):
    for base,mode in [(p.DATA/'latest','Refreshed provider snapshot'),(p.ARCH,'Bundled provider archive')]:
        f=base/(key+'.json')
        try:return cached(str(f),f.stat().st_mtime_ns),mode
        except (OSError,ValueError,KeyError,TypeError):continue
    st.error('No validated snapshot for '+key);st.stop()
@st.cache_data(show_spinner=False)
def coast():
    obj=json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text());lines=[]
    for f in obj['features']:
        g=f['geometry']
        if g['type']=='LineString':lines.append(g['coordinates'])
        elif g['type']=='MultiLineString':lines.extend(g['coordinates'])
    return lines
def basemap(region):
    f,ax=plt.subplots(figsize=(11,5 if region=='Global' else 6),layout='constrained')
    ax.set_facecolor('#edf2f6')
    ax.add_collection(LineCollection(coast(),colors='#405568',linewidths=.4,zorder=3));w,e,s,n=p.REGIONS[region]
    ax.set(xlim=(w,e),ylim=(s,n),xlabel='Longitude (°E)',ylabel='Latitude (°N)');ax.set_aspect('equal');ax.grid(alpha=.13)
    return f,ax
def style(key):
    if key=='event':return ListedColormap(EVENT_COLORS),BoundaryNorm(np.arange(-.5,4.5),4),[0,1,2,3],['No event','≥5 days','Uncertain','1–4 days']
    if key=='category':return ListedColormap(CAT_COLORS),BoundaryNorm(np.arange(-.5,6.5),6),list(range(6)),['0','1 moderate','2 strong','3 severe','4 extreme','5 beyond']
    if key=='duration':
        bounds=[-.5,.5,5.5,14.5,29.5,59.5,119.5,364.5,32767.5]
        return ListedColormap(['#c4d6e0','#f6e5a1','#f3c54c','#f08e39','#df5f38','#c23c51','#87296b','#4c246d']),BoundaryNorm(bounds,8),[0,3,10,22,45,90,240,1000],['0','1–5','6–14','15–29','30–59','60–119','120–364','365+']
    if key=='uncertainty':return 'Purples',matplotlib.colors.Normalize(0,6),list(range(7)),None
    if key=='anomaly':return 'RdBu_r',TwoSlopeNorm(vmin=-5,vcenter=0,vmax=5),None,None
    return 'turbo',matplotlib.colors.Normalize(-2,35),None,None
def map_plot(o,region,key):
    f,ax=basemap(region);y,x,v=a.field(o,region,key);cmap,norm,ticks,labels=style(key)
    # Render sampled points at actual positions, without synthesizing missing data.
    xx,yy=np.meshgrid(x,y);good=np.isfinite(v)
    sc=ax.scatter(xx[good],yy[good],c=v[good],s=6 if region=='Global' else 7,marker='s',linewidths=0,cmap=cmap,norm=norm,zorder=2)
    kwargs={'shrink':.75,'label':LABEL[key]}
    if ticks is not None:kwargs['ticks']=ticks
    cb=f.colorbar(sc,ax=ax,**kwargs)
    if labels is not None:cb.ax.set_yticklabels(labels,fontsize=8)
    ax.set_title(f"{LABEL[key]} · {o['valid_through']} UTC")
    return f
def show(f):st.pyplot(f,clear_figure=True);plt.close(f)
def provenance(o,mode):
    st.caption(f"{mode} · provider date {o['valid_through']} · historical/daily analyzed data, not prediction")
    with st.expander('Provider provenance'):
        if 'sst_status' in o:st.write('OISST status: '+o['sst_status']+'; anomaly baseline '+o['sst_anomaly_baseline']);st.write(o['crw_method'])
        for k,v in o.get('sources',{}).items():st.write(k+': '+v['url']);st.caption(v['sha256']+' | retrieved UTC '+v['retrieved_utc'])
        for c in o.get('citations',[]):st.write(c)
def day_selector(region=None):
    dates=p.dates()
    if not dates:st.error('No daily grids installed. Restore data/coastal_v10o/archive/');st.stop()
    d=st.selectbox('Observation date (UTC)',dates,index=len(dates)-1)
    if region is None:region=st.selectbox('Region',list(p.REGIONS))
    o,m=load(p.day_key(d));provenance(o,m);return o,region
def layer_link(k):
    path=p.ROOT/'google_earth/coastal_v10o'/k
    if path.is_file():st.download_button('Download latest packaged Google Earth layer',path.read_bytes(),path.name,'application/vnd.google-earth.kmz',key='dl_'+k)
def csv_grid(o,region,key):
    d=a.points(o,region,key);st.download_button('Download selected map values CSV',d.to_csv(index=False),f'{key}_{region}_{o["valid_through"]}.csv','text/csv',key='csv_'+key)
def map_page(key,region=None,layer=None):
    o,region=day_selector(region);s=a.summary(o,region,key)
    st.metric('Valid sampled cells',s['cells'])
    if key in ('anomaly','sst'):
        st.metric('Approximate latitude-weighted sampled mean',f"{s['mean']:.2f} °C")
        st.metric('Sampled maximum',f"{s['max']:.2f} °C")
        st.caption('OISST anomaly relative to 1971–2000; preliminary values may be revised. Some marginal-ice SST values are provider proxies. This anomaly is not the CRW heatwave threshold departure.')
    elif key=='category':
        st.metric('Sampled maximum category',int(s['max']))
        st.caption('Daily category is a thermal-intensity classification, NOT evidence of a five-day event. CRW 0=no thermal exceedance; 1 moderate, 2 strong, 3 severe, 4 extreme, 5 beyond extreme.')
    elif key=='duration':
        st.metric('Longest provider duration in sampled cells',f"{int(s['max'])} days")
        st.caption('Standard five-day event, with up to two gap days under the provider rules. The uncertainty layer marks periods that may be revised; positive duration does not establish a confirmed end date.')
    elif key=='event':
        z=a.event_summary(o,region);st.metric('Approximate sampled ongoing-event area share (not uncertain)',f"{100*z['ongoing']:.1f}%");st.metric('Approximate sampled uncertainty area share',f"{100*z['uncertain']:.1f}%")
        st.metric('Approximate candidate 1–4-day sampled area share',f"{100*z['candidate']:.1f}%")
        st.caption('State derived from CRW duration and uncertainty: established duration ≥5 days with zero uncertainty, 1–4 days are candidates, provider uncertainty takes precedence. Valid sampled-water weighting by cos(latitude), not a precise global ocean area estimate.')
    show(map_plot(o,region,key));st.caption('Global 2° sampling; regional 0.25° sampling. Blank = provider mask or missing, not zero. CRW sampled from its 0.05° grid; OISST native 0.25° grid. Color limits may clip extreme readings.')
    csv_grid(o,region,key)
    if key=='duration':
        st.subheader('Provider uncertainty period');show(map_plot(o,region,'uncertainty'))
    if region!='Global' and key=='anomaly':
        rows=[]
        for day in p.dates():
            q,_=load(p.day_key(day));s1=a.summary(q,region,'anomaly');rows.append({'date':day,'weighted_mean_°C':s1['mean']})
        st.subheader('Available observation-day trend');st.line_chart(pd.DataFrame(rows).set_index('date'))
    if layer:layer_link(layer)
def index_data():
    o,m=load('indices');provenance(o,m)
    st.caption('NOAA CPC seasons are assigned to their middle month (e.g., SON → October). Provider latest periods: '+', '.join(k.upper()+' '+v[:7] for k,v in o['latest'].items()))
    return o
def index_plot(d,key,label):
    f,ax=plt.subplots(figsize=(11,3.8),layout='constrained')
    v=d.value
    ax.bar(d.index,v,width=24,color=np.where(v>=0,'#c45d46','#3278ac'))
    ax.axhline(0,color='#536678',lw=.6)
    if key in ('oni','roni'):ax.axhline(.5,color='#8a5b31',ls='--');ax.axhline(-.5,color='#3b6680',ls='--')
    ax.set(ylabel=label,xlabel='Center month (ONI/RONI) or month (DMI)');ax.grid(axis='y',alpha=.2);show(f)
def enso(sign):
    o=index_data();key='roni';d=a.timeseries(o,key);latest=d.iloc[-1]
    st.metric('Latest CPC RONI (published index scale)',f'{latest.value:+.2f}',d.index[-1].strftime('%Y %b'),delta_color='off')
    st.caption('RONI is the NOAA CPC operational index; consult official CPC status and coupled ocean–atmosphere evidence. No live ENSO event declaration is made here.')
    st.link_button('NOAA CPC official ENSO monitoring','https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/')
    index_plot(d.tail(36),'roni','RONI')
    h=a.episodes(a.timeseries(o,'oni'),sign=sign)
    st.subheader('Historical warm ONI episodes' if sign==1 else 'Historical cold ONI episodes')
    st.caption('Retrospective ≥ +0.5°C or ≤ −0.5°C for at least five consecutive overlapping seasons; no inference from missing data, and latest run can remain open.')
    st.dataframe(h,hide_index=True);st.download_button('Historical episode CSV',h.to_csv(index=False),'oni_episodes.csv');layer_link('enso_region.kmz')
def timeline():
    o=index_data();key=st.radio('Published index',['oni','roni'],format_func=str.upper);d=a.timeseries(o,key)
    years=st.slider('Year range',d.index.year.min().item(),d.index.year.max().item(),(1990,d.index.year.max().item()))
    s=d[(d.index.year>=years[0])&(d.index.year<=years[1])]
    index_plot(s,key,'ONI (°C)' if key=='oni' else 'RONI index scale');st.download_button('Download selected index CSV',s.to_csv(),key+'.csv')
def iod():
    o=index_data();d=a.timeseries(o,'dmi')
    year=st.slider('Start year',int(d.index.year.min()),int(d.index.year.max()),1990)
    st.metric('Latest DMI',f"{d.iloc[-1].value:+.3f} °C",d.index[-1].strftime('%Y %b'),delta_color='off')
    st.caption('West (50–70°E, 10°S–10°N) minus southeast (90–110°E, 10°S–0°) SST anomaly. Sign is not a formal sustained IOD event declaration.')
    index_plot(d[d.index.year>=year],'dmi','DMI (°C)');st.download_button('Download DMI CSV',d.to_csv(),'dmi.csv');layer_link('iod_regions.kmz')
def monsoon():
    o=index_data();rain,m=load('rain');provenance(rain,m)
    st.caption(rain['kind']+'. The sample is an unweighted mean of four NASA POWER MERRA-2 locations, not India Meteorological Department all-India rainfall.')
    key=st.selectbox('Index for same-season comparison',['oni','roni','dmi'],format_func=str.upper)
    d=a.seasonal_join(o,rain,key)
    if len(d)<10:st.warning('Insufficient complete paired years');return
    yrs=st.slider('JJAS year range',int(d.year.min()),int(d.year.max()),(int(d.year.min()),int(d.year.max())))
    d=d[d.year.between(*yrs)]
    r,n=a.pearson(d);c=st.columns(2);c[0].metric('Pearson r',f'{r:+.3f}' if r is not None else 'Insufficient variation/data');c[1].metric('Complete paired years',n)
    f,ax=plt.subplots(figsize=(7,4),layout='constrained');ax.scatter(d['index'],d.rain_mm,c=d.year,cmap='viridis',s=35);ax.set(xlabel=key.upper()+' JJAS mean',ylabel='JJAS rainfall estimate (mm)',title='Same-season paired observations');ax.grid(alpha=.2);show(f)
    st.line_chart(d.set_index('year')['rain_mm']);st.caption('Descriptive correlation only: JJAS rainfall sum and mean of June–September index center months, complete years only. Does not establish causation or forecast rainfall; autocorrelation, trend and other climate drivers are not adjusted.')
    st.download_button('Download paired seasonal CSV',d.to_csv(index=False),'monsoon_paired.csv');layer_link('monsoon_sample_region.kmz')
def integrated():
    rows=[]
    try:
        days=p.dates();o,m=load(p.day_key(days[-1]));rows.append(dict(dataset='CRW/OISST matched day',source=m,date=o['valid_through'],note='OISST '+o['sst_status']))
        i,im=load('indices')
        rows.extend(dict(dataset=k.upper(),source=im,date=v,note=i['notes'][k]) for k,v in i['latest'].items())
        r,rm=load('rain');rows.append(dict(dataset='NASA POWER central India samples',source=rm,date=r['valid_through'],note=r['kind']))
    except IndexError:st.warning('No daily files')
    st.dataframe(pd.DataFrame(rows),hide_index=True)
    if st.button('Refresh provider datasets'):
        with st.spinner('Retrieving and validating provider data…'):
            results=p.refresh_all()
            for k,v in results.items():
                if v['ok']:st.success(k+': '+v['detail'])
                else:st.warning(k+': '+v['detail']+' — earlier valid archive retained.')
            from . import exports
            try:exports.generate()
            except Exception as exc:st.warning('Overlay generation failed: '+str(exc))
    path=p.ROOT/'google_earth/coastal_v10o/live_network.kml'
    if path.exists():st.download_button('Download network KML',path.read_bytes(),'live_network.kml','application/vnd.google-earth.kml+xml')
    if st.checkbox('Explore a daily map'):
        k=st.selectbox('Scientific field',list(LABEL),format_func=LABEL.get);map_page(k)
def page(n):
    st.title(TITLE[n]);st.caption('COASTAL-V1.0O · Scientific research / exploration · CPU-rendered maps')
    if n==545:map_page('event',layer='mhw_event_status.kmz')
    elif n==546:
        k=st.radio('Variable',['anomaly','sst'],format_func=LABEL.get);map_page(k,layer='sst_anomaly.kmz' if k=='anomaly' else 'sst_temperature.kmz')
    elif n==547:map_page('category',layer='mhw_category.kmz')
    elif n==548:map_page('duration',layer='mhw_duration.kmz')
    elif n==549:enso(1)
    elif n==550:enso(-1)
    elif n==551:timeline()
    elif n==552:iod()
    elif n==553:map_page('anomaly','Arabian Sea','arabian_sst_anomaly.kmz')
    elif n==554:map_page('anomaly','Bay of Bengal','bay_bengal_sst_anomaly.kmz')
    elif n==555:monsoon()
    elif n==556:integrated()

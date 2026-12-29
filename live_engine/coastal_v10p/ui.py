"""CPU-rendered Streamlit visualizations, suitable for Community Cloud."""
import json,io
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.colors import Normalize,TwoSlopeNorm
import streamlit as st
from . import providers as p,analysis as a
TITLES={557:'Global Cryosphere Monitor',558:'Arctic Sea Ice Extent',559:'Antarctic Sea Ice Extent',560:'Sea Ice Concentration',561:'Sea Ice Thickness',562:'Sea Ice Age',563:'Global Glacier Monitoring',564:'Greenland Ice Sheet Monitoring',565:'Antarctic Ice Sheet Monitoring',566:'Polar Ocean Temperature',567:'Historical Sea Ice Trends',568:'Integrated Polar Climate Digital Twin'}
LABEL={'ice_fraction':'Sea ice concentration (%)','sst_c':'Sea surface temperature (°C)','anomaly_c':'SST anomaly (°C)'}
COLORS={'ice_fraction':('Blues',Normalize(15,100)),'sst_c':('coolwarm',Normalize(-2,16)),'anomaly_c':('RdBu_r',TwoSlopeNorm(vmin=-5,vcenter=0,vmax=5))}
def load(k):
    try:return p.load(k)
    except FileNotFoundError:st.error('Dataset missing: '+k+'. Restore the archive directory.');st.stop()
def provenance(o,mode):
    st.caption(f"{mode} · valid through {o['valid_through']} · separate dataset time coverage")
    with st.expander('Data provenance and source'):
        st.write(o['citation'])
        for name,m in o['sources'].items():st.write(name+' — '+m['url']);st.caption('SHA-256 '+m['sha256']+' · obtained '+m['retrieved_utc'])
        if 'definition' in o:st.write(o['definition'])
def show(f):st.pyplot(f,clear_figure=True);plt.close(f)
def coast():
    q=json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text());return [np.asarray(f['geometry']['coordinates'],float) for f in q['features'] if f['geometry']['type']=='LineString']
def polar_plot(o,hem,key):
    y,x,v=a.grid(o,hem,key);xx,yy=np.meshgrid(x,y);good=np.isfinite(v)
    f,ax=plt.subplots(figsize=(7.2,6.2),subplot_kw={'projection':'polar'},layout='constrained')
    f.set_facecolor('#f4f7fa');ax.set_facecolor('#e6edf4')
    ax.set_theta_zero_location('N');ax.set_theta_direction(-1);ax.set_rlim(0,40);ax.set_rticks([10,20,30,40],labels=['80°','70°','60°','50°']);ax.set_rlabel_position(27)
    for q in coast():
        radius=90-q[:,1] if hem=='Arctic' else 90+q[:,1];radius=np.where((radius<=40)&(radius>=0),radius,np.nan);ax.plot(np.deg2rad(q[:,0]),radius,color='#758797',linewidth=.4,zorder=1)
    radius=90-yy[good] if hem=='Arctic' else 90+yy[good];values=v[good]*(100 if key=='ice_fraction' else 1)
    cmap,norm=COLORS[key];sc=ax.scatter(np.deg2rad(xx[good]),radius,c=values,s=9,marker='s',cmap=cmap,norm=norm,linewidths=0,zorder=3)
    ax.set_title(f"{hem} · {o['valid_through']} UTC",pad=18)
    f.colorbar(sc,ax=ax,shrink=.73,label=LABEL[key],pad=.08)
    return f
def globe_glacier(o):
    d=a.glacier_points(o);f,ax=plt.subplots(figsize=(11,5.3),layout='constrained')
    ax.set_facecolor('#e8f0f6')
    for q in coast():ax.plot(q[:,0],q[:,1],color='#8797a5',lw=.45)
    v=ax.scatter(d.longitude,d.latitude,c=d.mwe,cmap='RdBu',norm=TwoSlopeNorm(vmin=-3,vcenter=0,vmax=3),s=6,marker='s',linewidth=0)
    f.colorbar(v,ax=ax,label='Annual mass change (m water equivalent)',shrink=.76);ax.set(xlim=(-180,180),ylim=(-90,90),xlabel='Longitude',ylabel='Latitude',title=f"WGMS glacier mass change · hydrological year {o['grid_year']}");return f
def download_csv(d,key):st.download_button('Download displayed data CSV',d.to_csv(),f'{key}.csv','text/csv',key='csv_'+key)
def layer(file):
    path=p.ROOT/'google_earth/coastal_v10p'/file
    if path.is_file():st.download_button('Download packaged Google Earth layer',path.read_bytes(),path.name,'application/vnd.google-earth.kmz',key='dl_'+file)
def select_daily():
    days=p.polar_dates()
    if not days:st.error('No polar observations available');st.stop()
    day=st.selectbox('Observation date (UTC)',days,index=len(days)-1);o,m=load(p.polar_key(day));provenance(o,m);return o
def extent_page(hem):
    o,m=load('extent');provenance(o,m);d=a.extent_frame(o,hem);last=d.iloc[-1]
    c1,c2=st.columns(2);c1.metric('Latest provider extent',f'{last.extent_million_km2:.3f} million km²');c2.metric('Provider-reported missing area',f'{last.missing_million_km2:.3f} million km²')
    st.caption('Provider date '+d.index[-1].strftime('%Y-%m-%d')+' · extent is the area covered by grid cells with sea ice concentration at least 15%; not the sum of ice-covered fractions.')
    days=st.select_slider('Display duration',options=[30,90,180,365,730],value=365);recent=a.recent_compare(o,hem,days)
    st.line_chart(recent[['extent_million_km2']]);download_csv(recent,hem.lower()+'_extent')
    with st.expander('Compare seasonal histories'):
        years=list(range(int(d.index.year.min())+1,int(d.index.year.max())+1));selected=st.multiselect('Years',years,default=[years[-1],years[-2],years[-10]])
        f,ax=plt.subplots(figsize=(9,3.6),layout='constrained')
        for y in selected:
            t=a.recent_compare(o,hem,year=y);ax.plot(t.index.dayofyear,t.extent_million_km2,label=str(y))
        if selected:ax.legend()
        ax.set(xlabel='Day of year (leap years differ by one day)',ylabel='Million km²');show(f)
    layer(hem.lower()+'_extent.kmz')
def daily_page(key):
    o=select_daily();hem=st.radio('Pole',['Arctic','Antarctic'],horizontal=True)
    if key!='ice_fraction':key=st.radio('Field',['sst_c','anomaly_c'],format_func=lambda x:LABEL[x],horizontal=True)
    pts=a.points(o,hem,key);st.metric('Valid sampled cells',len(pts));st.metric('Latitude-weighted sampled mean',f"{a.sampled_mean(o,hem,key):.2f} {'%' if key=='ice_fraction' else '°C'}")
    if key=='ice_fraction':st.info('OISST ice is a packed fractional field; displayed as percent. Missing/blank cells are not assumed ice-free; the mean is only for valid sampled cells, not hemispheric coverage.')
    else:st.caption('OISST analyzed SST includes ice-related estimates near sea ice. Daily anomaly reference period 1971–2000. Do not treat as direct measurements at every cell.')
    show(polar_plot(o,hem,key));st.caption('Native 0.25° grid sampled every 1° poleward of 50°; actual sampled points, no interpolation. Preliminary data can change.')
    download_csv(pts,hem.lower()+'_'+key)
    layer(hem.lower()+'_'+{'ice_fraction':'concentration','sst_c':'sst','anomaly_c':'anomaly'}[key]+'.kmz')
def thickness():
    o,m=load('piomas');provenance(o,m);key=st.radio('Model field',['thickness','volume'],horizontal=True)
    d=a.piomas_frame(o,key);years=st.slider('Years',(int(d.index.year.min())),int(d.index.year.max()),(2000,int(d.index.year.max())))
    d=d[(d.index.year>=years[0])&(d.index.year<=years[1])]
    st.metric('Last value in selected interval',f"{d[key].iloc[-1]:.3f} {o['units'][key]}")
    freq=st.radio('Time aggregation',['Daily','Monthly mean'],horizontal=True);shown=d if freq=='Daily' else d.resample('MS').mean().dropna()
    st.line_chart(shown);download_csv(shown,key);st.warning('PIOMAS is an Arctic model estimate, not local or Antarctic thickness. Last provided record '+o['latest'][key]+'.')
    layer('piomas_arctic.kmz')
def age():
    o,m=load('age');provenance(o,m);st.warning('Historical September minimum-week age-class areas only. NASA/NSIDC weekly grid is not bundled; do not interpret this chart as current age distribution.')
    upload=st.file_uploader('Optional newer summary CSV (Year,1YI,2YI,3YI,4YI,5+YI in square miles; same September minimum-week definition)',type=['csv'],key='age_upload')
    if upload is not None:
        try:
            rows=p.age_rows(upload.getvalue());o=dict(o,rows=rows,valid_through=str(rows[-1][0]));st.caption('Session-only user-supplied summary, not independently verified.')
        except ValueError as e:st.error(str(e))
    mode=st.radio('Units',['Area (million km²)','Percentage of reported age classes'],horizontal=True);d=a.age_frame(o,mode.startswith('Percentage'))
    f,ax=plt.subplots(figsize=(10,4.2),layout='constrained');ax.stackplot(d.index,*[d[k] for k in d],labels=d.columns,colors=['#c8e5f2','#85b6da','#6095c9','#405b93','#252a54']);ax.legend(ncol=3,loc='upper right');ax.set(ylabel=mode,xlabel='Year');show(f);download_csv(d,'age_distribution')
    st.link_button('NSIDC weekly Sea Ice Age data access','https://nsidc.org/data/nsidc-0611/versions/4')
    with st.expander('Import an authorized NSIDC weekly age NetCDF'):
        st.caption('For NSIDC-0611 annual files: select the weekly index. The native 722 × 722 equal-area grid is displayed, not georeferenced geographic points. User session only; no provider download or fabricated age layers.')
        ncfile=st.file_uploader('NSIDC age NetCDF',type=['nc','nc4'],key='age_netcdf')
        if ncfile is not None:
            try:
                raw=ncfile.getvalue();name,n=p.age_grid_info(raw);idx=st.slider('Week index',1,n,1) if n>1 else 1
                vals,label=p.age_grid_week(raw,idx-1);m=np.where((vals>=1)&(vals<=16),np.minimum(vals,5),np.nan)
                fig,ax=plt.subplots(figsize=(7,6),layout='constrained')
                from matplotlib.colors import ListedColormap,BoundaryNorm
                sc=ax.imshow(m,cmap=ListedColormap(['#a5dce9','#72a8d2','#4d7ab5','#40518c','#25264b']),norm=BoundaryNorm([.5,1.5,2.5,3.5,4.5,5.5],5))
                cb=fig.colorbar(sc,ax=ax,ticks=[1,2,3,4,5]);cb.ax.set_yticklabels(['1st','2nd','3rd','4th','5th+'])
                ax.set(title=label,xlabel='Grid column',ylabel='Grid row');show(fig)
                st.caption('Blank = open water / below 15% ice, land, not calculated or missing. File provided by user; scientific provenance must be verified independently.')
            except (OSError,ValueError,KeyError) as exc:st.error(str(exc))
    layer('arctic_age_archive.kmz')
def glaciers():
    o,m=load('glaciers');provenance(o,m);region=st.selectbox('Glacier region code',['World',*sorted(o['regions'])]);d=a.glacier_frame(o,region)
    yr=st.slider('Hydrological end year',int(d.index.min()),int(d.index.max()),int(d.index.max()));r=d.loc[yr]
    st.metric('Annual glacier mass change',f"{r['gt']:.2f} ± {r.gt_sigma:.2f} Gt");st.caption('Hydrological year '+str(yr)+' · provider 1-sigma uncertainty. WGMS annually downscaled satellite and in-situ estimates; ice sheets are separate.')
    f,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(d.index,d['gt'],color='#1c7797');ax.fill_between(d.index,d['gt']-d.gt_sigma,d['gt']+d.gt_sigma,color='#a5d3e4',alpha=.5);ax.axhline(0,lw=.6,color='gray');ax.set(ylabel='Annual Gt',xlabel='Hydrological end year');show(f);download_csv(d,'glaciers_'+region)
    st.subheader('Worldwide gridded mass change — latest provider year');show(globe_glacier(o));st.caption('The gridded map is fixed to '+str(o['grid_year'])+' regardless of selected historical summary year. Blank cells have no jointly valid grid fields.')
    layer('glacier_mass_change.kmz')
def sheets(region):
    o,m=load('sheets');provenance(o,m);d=a.sheet_frame(o,region);st.warning('Historical NASA classroom release, April 2002–September 2022. Not current telemetry.')
    last=d.iloc[-1];st.metric('Last reported change relative to April 2002',f"{last.mass_change_gt:,.2f} ± {last.uncertainty_gt:.2f} Gt")
    f,ax=plt.subplots(figsize=(10,4.5),layout='constrained');# do not connect across long missing GRACE intervals
    x=d.index.to_numpy();y=d.mass_change_gt.to_numpy();u=d.uncertainty_gt.to_numpy()
    for i,j in zip([0,*[k+1 for k,v in enumerate(np.diff(x)) if v>.25]],[*[k+1 for k,v in enumerate(np.diff(x)) if v>.25],len(x)]):
        ax.plot(x[i:j],y[i:j],color='#2b78a3');ax.fill_between(x[i:j],y[i:j]-u[i:j],y[i:j]+u[i:j],color='#aed4e8',alpha=.7)
    ax.set(xlabel='Provider decimal year',ylabel='Mass change (Gt)',title=region+' cumulative mass anomaly');show(f);download_csv(d,region.lower()+'_mass')
    st.link_button('NASA GRACE ice sheet data portal','https://sealevel.nasa.gov/vital-signs/'+region.lower()+'/')
    layer(region.lower()+'_ice_sheet.kmz')
def trends():
    o,m=load('extent');provenance(o,m);hem=st.radio('Hemisphere',['Arctic','Antarctic'],horizontal=True);month=st.selectbox('Calendar month',list(range(1,13)),index=8)
    d=a.monthly_means(o,hem,month);span=st.slider('Year range',int(d.year.min()),int(d.year.max()),(int(d.year.min()),int(d.year.max())));d=d[d.year.between(*span)]
    if len(d)<3:st.warning('Select at least three available years.');return
    fit=a.fit_trend(d);st.metric('Descriptive linear change per decade',f"{fit['slope_per_decade']:+.3f} million km²")
    f,ax=plt.subplots(figsize=(10,4),layout='constrained');ax.plot(d.year,d.mean_extent_million_km2,'.-',label='Available daily-record monthly mean');ax.plot(fit['years'],fit['fitted'],'--',label='OLS fit');ax.legend();ax.set(xlabel='Year',ylabel='Million km²');show(f)
    st.caption('Computed from available daily records, not the official monthly index. ≥80% calendar coverage (≥45% for historical alternate-day sampling through July 1987), near month-end required. No prediction, uncertainty significance, or attribution inferred.')
    download_csv(d,'sea_ice_trends')
def overview(integrated=False):
    if integrated and st.button('Refresh public daily/PIOMAS sources'):
        with st.spinner('Validating provider snapshots…'):
            status=p.refresh_all()
        for k,v in status.items():st.write(k+': '+('OK' if v['ok'] else 'Retained archive')+' · '+v['detail'])
    e,mode=load('extent');provenance(e,mode);cols=st.columns(2)
    for col,hem in zip(cols,['Arctic','Antarctic']):
        d=a.extent_frame(e,hem);col.metric(hem+' extent',f"{d.extent_million_km2.iloc[-1]:.3f} million km²");col.caption(d.index[-1].strftime('%Y-%m-%d'))
    st.subheader('Independent scientific dataset dates')
    rows=[]
    for key in ['piomas','age','glaciers','sheets']:
        o,m=load(key);rows.append({'Dataset':key,'Valid through':o['valid_through'],'Source mode':m})
    dates=p.polar_dates()
    rows.append({'Dataset':'OISST polar grids','Valid through':dates[-1] if dates else 'Unavailable','Source mode':'Dated daily frames'})
    st.dataframe(rows,hide_index=True);st.caption('The cryosphere overview combines independent datasets and dates. Older data are not refreshed merely by rerunning the page.')
    if dates:
        o=select_daily();c=st.columns(2)
        for col,hem in zip(c,['Arctic','Antarctic']):
            with col:show(polar_plot(o,hem,'ice_fraction'))
    if integrated:
        key=st.radio('Additional analysis',['Glacier global series','Ice sheet history','PIOMAS thickness'],horizontal=True)
        if key=='Glacier global series':
            o,m=load('glaciers');st.line_chart(a.glacier_frame(o)[['gt']])
        elif key=='Ice sheet history':
            o,m=load('sheets');st.line_chart(pd.DataFrame(o['rows'],columns=['Year','Greenland','G sigma','Antarctica','A sigma']).set_index('Year')[['Greenland','Antarctica']])
        else:
            o,m=load('piomas');st.line_chart(a.piomas_frame(o,'thickness'))
def page(number):
    st.title(TITLES[number])
    {557:lambda:overview(),558:lambda:extent_page('Arctic'),559:lambda:extent_page('Antarctic'),560:lambda:daily_page('ice_fraction'),561:thickness,562:age,563:glaciers,564:lambda:sheets('Greenland'),565:lambda:sheets('Antarctica'),566:lambda:daily_page('sst_c'),567:trends,568:lambda:overview(True)}[number]()

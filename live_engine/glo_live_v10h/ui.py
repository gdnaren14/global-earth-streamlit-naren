"""CPU rendered maps, aligned time series, explicit source identity and uncertainty."""
import io
import numpy as np,pandas as pd,matplotlib.pyplot as plt,streamlit as st
from matplotlib.collections import LineCollection
from PIL import Image
from . import ARCH,DATA
from . import science as s
from .acquire import SITES,WEATHER
from .official import AGENCIES
from .private_teesta import private_geometry
from .io import get,verified
from .export import kmz
TITLES=['Transboundary River Basin Monitoring','Indus Basin Monitoring','Ganga Basin Monitoring','Brahmaputra–Yarlung Tsangpo Monitoring','Teesta Basin Monitoring','Koshi Basin Monitoring','Gandaki Basin Monitoring','Karnali Basin Monitoring','Himalayan River Discharge Anomalies','Snowmelt and Runoff Scenario','Extreme Precipitation Review','Satellite Flood Extent Observations','Historical Flood Event Analysis','Official Hydrological Warning Integration','Integrated Himalayan River Basin Observatory']
PAGE_IDS={107:'indus',108:'ganga',109:'brahmaputra',110:'teesta',111:'koshi',112:'gandaki',113:'karnali'}
def table(d,key):
 if d is None or d.empty:st.info('No qualifying records in this dataset or selection.');return
 st.dataframe(d,use_container_width=True,hide_index=True);st.download_button('Download CSV',d.to_csv(index=False),key+'.csv',key='csv'+key)
def map_view(ids,all_bounds=False):
 fig,ax=plt.subplots(figsize=(11,5))
 p=s.point_table()
 for id in ids:
  ref=s.basins().get(id) or (private_geometry() if id=='teesta' else None)
  if ref:
   meta,g=ref;polys=[g] if g.geom_type=='Polygon' else g.geoms
   seg=[np.asarray(a.exterior.coords) for a in polys]
   ax.add_collection(LineCollection(seg,linewidths=1.05,colors='#3788ac'));ax.autoscale_view()
  if not p.empty:
   for _,r in p[p.basin_id.eq(id)].iterrows():
    ax.scatter(r.grid_lon,r.grid_lat,color='#d17416',s=24);ax.annotate(id,(r.grid_lon,r.grid_lat),xytext=(4,4),textcoords='offset points',fontsize=8)
 if all_bounds:ax.set_xlim(65,100);ax.set_ylim(22,39)
 else:ax.margins(.12)
 ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.grid(alpha=.15);ax.set_aspect('equal',adjustable='datalim')
 fig.tight_layout();st.pyplot(fig);plt.close(fig)
def lines(d,cols,ylabel,forecast=False):
 if d is None or d.empty:return
 fig,ax=plt.subplots(figsize=(10,3.5))
 x=pd.to_datetime(d.date)
 for c in cols:
  if c in d:ax.plot(x,d[c],label=c.replace('_',' '),lw=1.4)
 if forecast:
  p=get('discharge')
  if p:ax.axvline(pd.Timestamp(p['retrieval_date']),c='#8a6ca2',ls='--',label='snapshot date (UTC)')
 ax.set_ylabel(ylabel);ax.legend(fontsize=8);ax.grid(alpha=.2);fig.autofmt_xdate();fig.tight_layout();st.pyplot(fig);plt.close(fig)
def hydro(id):
 p=get('discharge')
 if not p:st.info('No discharge snapshot available.');return
 q=s.discharge_table(id);d,meta=s.series(p,id,'river_discharge')
 st.caption(f"Source retrieval UTC: {p['retrieved_utc']}; returned model coordinates: {meta['grid_lat']:.4f}°, {meta['grid_lon']:.4f}°. Values not gauge measurements.")
 lines(q,['river_discharge','reference_median','reference_p95'],'m³/s',True);table(q,id+'_discharge')
def page(number):
 st.title(TITLES[number-106]);st.caption(f'GLO-LIVE-V1.0H · GLO{number:03d} · Research data, not official warnings or calibrated flood predictions.')
 if number in (106,107,108,109,110,111,112,113):
  ids=[x[0] for x in SITES] if number==106 else s.GROUPS[PAGE_IDS[number]]
  st.caption('Historical HydroBASINS study catchments, not exact gauge drainage areas or jurisdiction boundaries. RGI inventory is dated; nested basins overlap, so do not sum glacier counts.')
  map_view(ids,number==106)
  table(s.basin_inventory(ids),'reference_'+str(number));p=s.point_table()
  if not p.empty:table(p[p.basin_id.isin(ids)],'grid_'+str(number))
  if 'teesta' in ids:
   st.info('Teesta uses the model grid returned near Kaunia (published station coordinate); no actual gauge values or Teesta glacier counts are bundled.')
   q=private_geometry()
   if q:st.caption(q[0]['attribution']);st.write({k:q[0][k] for k in ('hydrobasins_id','up_area_km2','upstream_subbasins')})
   else:st.caption('Optional private HydroBASINS Kaunia study catchment: follow the README instructions. No Teesta boundary published by default.')
  pick=st.selectbox('Model grid',ids,format_func=lambda v:next(x[1] for x in SITES if x[0]==v));hydro(pick)
 elif number==114:
  st.caption('Seasonal empirical percentiles of same-returned-grid GloFAS 2001–2020 modeled values, using ±15 days around the calendar date. Not calibrated return periods, warning levels or flood probabilities.')
  id=st.selectbox('Model grid',[x[0] for x in SITES]);q=s.discharge_table(id);lines(q,['river_discharge','reference_median','reference_p95'],'m³/s',True);lines(q,['percentile'],'Seasonal percentile (%)');table(q,'seasonal_discharge')
 elif number==115:
  st.warning('Uncalibrated one-point snow reservoir. Assumed density, initial SWE, melt factor and runoff fraction; not whole-basin or measured glacier melt.')
  id=st.selectbox('ERA5 mountain grid',[x[0] for x in WEATHER]);initial=st.slider('Initial scenario snow water equivalent (mm)',0,1000,100);factor=st.slider('Degree-day factor (mm/°C/day)',0.,10.,3.);coeff=st.slider('Runoff fraction',0.,1.,.5)
  d=s.runoff(id,initial,factor,coeff);lines(d,['total_precipitation_mm','melt_mm_we','runoff_index_mm'],'mm/day');lines(d,['SWE_end_mm'],'Scenario SWE (mm)');table(d,'snowmelt_runoff')
 elif number==116:
  st.caption('Delayed ERA5 grid reanalysis. Wet-day 2001–2020 seasonal sample (at least 1 mm/day), ±15 calendar days, minimum 15 years and 100 observations. Not a rainfall warning.')
  id=st.selectbox('Mountain grid',[x[0] for x in WEATHER]);q=s.rain_table(id);lines(q,['precipitation_sum','reference_p95'],'mm/day');table(q,'rainfall_reference')
 elif number==117:
  raw,m=s.viirs()
  if raw:
   fig,ax=plt.subplots(figsize=(12,5));w,south,e,n=m['bbox'];ax.imshow(Image.open(io.BytesIO(raw)),extent=[w,e,south,n],interpolation='nearest');ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.set_title('NASA VIIRS 3-day rendered flood product · requested '+m['requested_date']);st.pyplot(fig);plt.close(fig);st.caption(m['definition']);st.write('Retrieval UTC:',m['retrieved_utc'])
   st.image(str(verified(ARCH/'flood_legend.png')),caption='NASA GIBS source layer legend (archived)')
   st.download_button('Download source rendered PNG',raw,m['file'])
  else:st.info('No current imagery snapshot.')
  with st.expander('Historical rendered VIIRS layer: 2025-08-15'):
   st.image(str(verified(ARCH/'flood_2025-08-15.png')),caption='Separate historical image; not a verified flood event or numeric mask')
  st.markdown('[NASA flood observation portal](https://lance.modaps.eosdis.nasa.gov/flood/) · [Global Flood Database](https://global-flood-database.floodbase.com/)')
  st.subheader('Authorized classified flood mask import')
  st.caption('Normalized uint8 GeoTIFF EPSG:6933, nodata=255. Classes 0 valid nonflood, 1 mapped flood, 2 permanent water, 255 unknown. No conversion from WMS colors.')
  source=st.text_input('Dataset/granule and classification source ID');f=st.file_uploader('Normalized GeoTIFF',type=['tif','tiff'])
  if f:
   try:st.json(s.flood_mask(f.getvalue(),source))
   except Exception as e:st.error(str(e))
 elif number==118:
  a,b=s.historical_events();st.caption('GDACS bounded regional point catalogue and three documented case studies. Reported centres are not mapped flood extents.')
  table(a,'historical_gdacs');table(b,'case_studies')
  for _,r in b.iterrows():st.markdown(f"[{r['name']}]({r['source_url']})")
  st.download_button('Download historical catalogue CSV template',(DATA/'templates/flood_events.csv').read_bytes(),'flood_events.csv')
  f=st.file_uploader('Authorized event catalogue',type='csv')
  if f:
   try:table(s.import_catalogue(f.getvalue()),'imported_events')
   except ValueError as e:st.error(str(e))
 elif number==119:
  st.warning('Official sources control warnings. A bounded or stale feed with no matches does not mean no danger. Confirm latest notices directly with agencies.')
  p=s.official_snapshot();st.write({k:p[k] for k in ('retrieved_utc','index_entries','attempted','retrieved_documents','errors') if k in p});table(s.warning_rows(p),'official_cap')
  for n,u in AGENCIES.items():st.markdown(f'[{n}]({u})')
 elif number==120:
  p=s.point_table();a,b=s.historical_events();left,mid,right=st.columns(3);left.metric('Returned river grids',len(p));mid.metric('Historical GDACS records',len(a));right.metric('Weather model grids',len((get('weather') or {}).get('rows',[])))
  map_view([x[0] for x in SITES],True)
  st.subheader('Provider status');table(pd.DataFrame((get('status') or {}).get('providers',[])),'provider_status')
  st.download_button('Download Google Earth KMZ',kmz(),'himalayan_basin_observatory.kmz','application/vnd.google-earth.kmz')

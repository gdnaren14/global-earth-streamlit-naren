"""CPU visualizations for Edge/Streamlit; no Cesium/WebGL required."""
import json,os
import numpy as np,pandas as pd,matplotlib.pyplot as plt
import streamlit as st
from matplotlib.collections import LineCollection
from shapely.geometry import shape
from . import DATA
from . import science as s,network as n
from .io import get
from .export import kmz
TITLES=[
'Himalayan River Network','River Reach Topology and Basin Membership','Glacier–Lake Terrain Connectivity','Local DSM Catchment Delineation','SWOT Relative Storage Change','Historical GLOF Hydrograph Import','Hypothetical Release Hydrograph','Conceptual River Flow Routing','Synthetic Terrain Water Connectivity','Mapped Infrastructure River Proximity','Hydrological Gauge Station Import','SWOT RiverSP Catalogue and Discharge Import','GloFAS Modeled River Discharge','Historical Multi-Hazard Association','Integrated Himalayan Hydrology Observatory']
def table(d,name='review'):
 if d is None or len(d)==0:st.info('No qualifying data available for this selection.');return
 st.dataframe(d,use_container_width=True,hide_index=True)
 st.download_button('Download CSV',d.to_csv(index=False).encode(),name+'.csv',key='csv_'+name)
def chart(d,x,ys,ylabel):
 if d.empty:return
 fig,ax=plt.subplots(figsize=(10,3.4))
 for y in ys:ax.plot(d[x],d[y],label=y,lw=1.4)
 ax.set_ylabel(ylabel);ax.legend(loc='best',fontsize=8);ax.grid(alpha=.2);fig.autofmt_xdate();fig.tight_layout();st.pyplot(fig);plt.close(fig)
def raster(a,title,cmap='terrain',mask=None):
 fig,ax=plt.subplots(figsize=(7,5));im=ax.imshow(a,cmap=cmap);fig.colorbar(im,ax=ax,shrink=.8)
 if mask is not None:ax.contour(mask.astype(float),levels=[.5],colors=['#16c5e9'],linewidths=1.0)
 ax.set_title(title);ax.set_xlabel('Grid column');ax.set_ylabel('Grid row');fig.tight_layout();st.pyplot(fig);plt.close(fig)
def lines(ax,features,color,width=.6):
 seg=[]
 for f in features:
  g=f['geometry'];t=g['type'];c=g['coordinates']
  if t=='LineString':seg.append(c)
  elif t in ('MultiLineString','Polygon'):seg.extend(c)
  elif t=='MultiPolygon':
   for p in c:seg.extend(p)
 if seg:ax.add_collection(LineCollection(seg,colors=color,linewidths=width));ax.autoscale()
@st.cache_data(show_spinner=False,ttl=900)
def cached_net():return n.network()
@st.cache_data(show_spinner=False,ttl=1800)
def local():return s.local_connectivity()
def need_network():
 st.caption(n.ATTR);st.markdown('[HydroRIVERS source]('+n.TERMS+') · [Source license]('+n.LICENSE+')')
 if os.environ.get('GLO_PRIVATE_NETWORK')!='1':
  st.info('Private HydroRIVERS layer disabled on public deployments. For private research set GLO_PRIVATE_NETWORK=1, review the source terms, then acquire the archive. Do not publish the cache.')
  return None
 agree=st.checkbox('I accept the HydroSHEDS source terms for my private research use.')
 if not agree:return None
 d=cached_net()
 if d:return d
 st.info('Private river network not downloaded. Official extraction is available after accepting the terms; the raw archive is not redistributed.')
 if st.button('Acquire river network (~86 MB archive)',disabled=not agree):
  try:
   with st.spinner('Downloading and extracting selected river reaches…'):n.prepare(accept=True)
   cached_net.clear();st.rerun()
  except Exception as e:st.error('Acquisition failed: '+str(e)[:180])
 return None
def imported(kind):
 cols=s.SCHEMAS[kind];st.download_button('Download empty import template',','.join(cols)+'\n',kind+'_template.csv')
 f=st.file_uploader('Upload authorized provider CSV',type='csv')
 if f:
  try:
   d=s.imported(f.getvalue(),kind);table(d,kind)
   good=d[d.quality.eq('good')] if 'quality' in d else d
   group={'hydrograph':'gauge_id','gauge':'station_id','riversp':'reach_id'}[kind]
   v=st.selectbox('Series ID',list(good[group].unique())) if not good.empty else None
   if v is not None:
    q=good[good[group].eq(v)]
    if kind=='gauge':
     source=st.selectbox('Source ID',list(q.source_id.unique()));q=q[q.source_id.eq(source)]
     q=q.sort_values('time');chart(q,'time',['water_level_m'],'m');chart(q,'time',['discharge_m3_s'],'m³/s')
    else:
     if kind=='hydrograph':
      source=st.selectbox('Source ID',list(q.source_id.unique()));q=q[q.source_id.eq(source)]
     chart(q.sort_values('time'),'time',['discharge_estimate_m3_s' if kind=='riversp' else 'discharge_m3_s'],'m³/s')
  except ValueError as e:st.error(str(e))
def page(number):
 st.title(TITLES[number-91]);st.caption(f'GLO-LIVE-V1.0G · GLO{number:03d} · Research only — not an operational warning or flood prediction.')
 if number in (91,92):
  d=need_network()
  if not d:
   fig,ax=plt.subplots(figsize=(9,4));lines(ax,s.archive('basins.geojson')['features'],'#478fbe');ax.set_title('Historical study basin boundaries — not rivers');ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');st.pyplot(fig);plt.close(fig);return
  g=n.graph(d['features']);st.write(n.counts(g));st.caption(d['selection'])
  if number==91:
   fig,ax=plt.subplots(figsize=(12,5));lines(ax,d['features'],'#458db8',.22);ax.set_xlim(67,105);ax.set_ylim(25,40);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.set_title('HydroRIVERS selected network');st.pyplot(fig);plt.close(fig)
  else:
   start=st.number_input('HYRIV_ID',min_value=1,max_value=999999999,value=int(next(iter(g))),step=1)
   if start not in g:st.warning('Reach not present in regional selection.');return
   chain,stop=n.trace(g,start);st.info(stop)
   rows=[]
   for f in chain:
    p=f['properties'];c=shape(f['geometry']).representative_point();rows.append(dict(p,study_basin_candidates=', '.join(s.basin_labels(c.x,c.y))))
   table(pd.DataFrame(rows),'reach_trace')
   fig,ax=plt.subplots(figsize=(8,5));lines(ax,chain,'#427aaf',1.3);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');st.pyplot(fig);plt.close(fig)
 elif number in (93,94):
  d,z,m,dr,mask,clipped,route=local()
  st.caption('Copernicus DSM 90 m crop · historical RGI and lake boundaries. Terrain-based connections are not verified hydraulic pathways.')
  if number==93:table(d,'glacier_connectivity');raster(z,'Imja DSM — representative-point catchment',mask=mask)
  else:
   st.metric('Selected-cell upstream area in crop (km²)',f'{mask.sum()*m["pixel_m"]**2/1e6:.3f}');st.write('Clipped boundary:',clipped);raster(np.log10(dr['accumulation']+1),'Log contributing cells (D8)',cmap='viridis',mask=mask)
   st.caption('The selected cell is a historical lake representative point, not a verified outlet.')
 elif number==95:
  st.caption('SWOT PLD segments, strict WSE/area screening. Relative storage approximation only, not total volume or verified glacier-lake identity. Bounds are endpoint reported uncertainty envelopes.')
  d=s.storage();table(d,'relative_storage')
  if not d.empty:
   id=st.selectbox('PLD segment',list(d.pld_id.unique()));q=d[d.pld_id==id].copy();q['end']=pd.to_datetime(q.end_utc,utc=True);chart(q,'end',['relative_storage_change_m3','lower_bound_m3','upper_bound_m3'],'m³')
 elif number==96:
  st.caption('Historical event inventory does not contain a discharge time series. Upload a documented observed hydrograph.')
  table(s.events()[['source_id','country','lake','date','date_min','date_max']],'historical_glof');imported('hydrograph')
 elif number==97:
  st.warning('Fictional release volume and duration, not linked to a lake, dam or location.')
  v=st.number_input('Hypothetical release volume (m³)',1000,10000000,100000,1000);t=st.slider('Duration (min)',10,360,120)
  d=s.triangle(v,t);chart(d,'seconds',['discharge_m3_s'],'m³/s');table(d,'synthetic_hydrograph')
 elif number==98:
  st.warning('Fictional conceptual channels, no calibrated terrain or forecast.')
  v=st.number_input('Synthetic input volume (m³)',1000,10000000,100000,1000);tau=st.slider('Reservoir time constant (min)',5,120,30)
  d,b=s.routed(v,120,tau,3);st.write(b);chart(d,'minute',[c for c in d if c.endswith('m3_s')],'m³/s');st.write('Illustrative uniform-flow example:',s.manning())
 elif number==99:
  st.warning('Entirely synthetic topography. No geographic coordinates, settlements or flood extents.')
  z,mask=s.synthetic_connect(st.slider('Relative water level (arbitrary depth units)',0.,10.,2.));raster(z,'Synthetic connected low cells',mask=mask);st.metric('Connected grid cells',int(mask.sum()))
 elif number==100:
  if need_network() is None:return
  d=s.osm_proximity();st.caption('© OpenStreetMap contributors · ODbL. Geometric proximity only — not exposure, inundation or population.')
  threshold=st.slider('Distance filter (m)',50,2000,250)
  if not d.empty:table(d[d.nearest_mapped_reach_m<=threshold],'osm_proximity')
 elif number==101:
  st.markdown('[Nepal Department of Hydrology and Meteorology](https://www.dhm.gov.np/) · [India Central Water Commission](https://cwc.gov.in/)')
  st.info('No authorized live gauge values are bundled. Import verified station data using the documented units and source ID.');imported('gauge')
 elif number==102:
  st.markdown('[NASA SWOT RiverSP collection](https://podaac.jpl.nasa.gov/dataset/SWOT_L2_HR_RiverSP_D) · [Earthdata Search](https://search.earthdata.nasa.gov/)')
  st.caption('Metadata footprints are not discharge observations. Authorized RiverSP estimates need explicit quality and uncertainty.')
  r=get('riversp_catalogue');table(pd.DataFrame(r['rows'] if r else s.archive('river_catalogue.json')['entries']),'riversp_catalogue');imported('riversp')
 elif number==103:
  p=get('flood');st.caption('Open-Meteo GloFAS modeled discharge — not gauge measurement. Returned grid coordinates can differ from requested site.')
  if p:
   st.write('Retrieved UTC:',p['retrieved_utc']);d=pd.DataFrame(p['rows']);site=st.selectbox('Model point',list(d.site.unique()));q=d[d.site==site].copy();q['day']=pd.to_datetime(q.date);chart(q,'day',['discharge_m3_s'],'m³/s');table(q,'modeled_discharge')
  else:st.info('No valid provider snapshot.')
 elif number==104:
  st.caption('Date and distance matches are catalogued coincidences, never evidence of triggering. Catalogues have different coverage, time windows and reporting bias.')
  radius=st.slider('Distance (km)',10,200,50);days=st.slider('Calendar days either side',0,30,7)
  table(s.associations(radius,days),'historical_associations')
 elif number==105:
  a,b,c=st.columns(3);a.metric('Historical regional GLOF rows',len(s.events()));b.metric('Model grid points',len({r['site'] for r in (get('flood') or {}).get('rows',[])}));c.metric('Accepted storage intervals',len(s.storage()))
  st.subheader('Provider refresh status');table(pd.DataFrame((get('status') or {}).get('providers',[])),'provider_status')
  st.download_button('Download Google Earth KMZ',kmz(),'himalayan_hydrology_review.kmz','application/vnd.google-earth.kmz')
  st.caption('KMZ includes historical and model locations; no synthetic inundation or private HydroRIVERS data.')

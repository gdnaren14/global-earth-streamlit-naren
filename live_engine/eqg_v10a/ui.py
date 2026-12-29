"""CPU maps, source-specific rolling windows, real periodic Streamlit fragments."""
from datetime import datetime,timedelta
from functools import lru_cache
import json
from io import BytesIO
import streamlit as st
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from . import events as e,glaciers as g,kml
@st.cache_resource
def store():return e.Store()
@lru_cache(maxsize=1)
def coast():
 d=json.loads((e.ARCH/'world_coastlines.geojson').read_text());out=[]
 for f in d['features']:
  p=f['geometry'];out.extend([p['coordinates']] if p['type']=='LineString' else p['coordinates'] if p['type']=='MultiLineString' else [])
 return [np.asarray(v) for v in out]
def plot_events(rows,region,radius):
 fig,ax=plt.subplots(figsize=(10,5.5),layout='constrained');ax.set_facecolor('#e7f0f4')
 for l in coast():ax.plot(l[:,0],l[:,1],color='#6c8593',lw=.55)
 if region=='Global':ax.set(xlim=(-180,180),ylim=(-85,85))
 elif region=='Peru':ax.set(xlim=(-84,-67),ylim=(-20,2))
 else:
  y,x=e.CENTER;span=radius/110.5;ax.set(xlim=(x-span*1.15,x+span*1.15),ylim=(y-span*1.1,y+span*1.1));ax.scatter(x,y,c='black',marker='+',s=100,label='Chikkamagaluru reference point')
 for agency,color in [('USGS','#d66b31'),('NCS','#176da0')]:
  r=[p for p in rows if p['source']==agency]
  if r:ax.scatter([p['lon'] for p in r],[p['lat'] for p in r],s=[12+max(0,p['mag'])**2*2 for p in r],c=color,edgecolor='white',linewidth=.45,alpha=.85,label=agency)
 if ax.get_legend_handles_labels()[0]:ax.legend(loc='best',fontsize=8)
 ax.set(xlabel='Longitude (°)',ylabel='Latitude (°)',title=region+' · reported events in selected time window');ax.grid(alpha=.2);st.pyplot(fig);plt.close(fig)
def earthquake_page(region):
 st.title(region+' live earthquake events');st.caption('Automatic provider retrieval • reported earthquakes, not prediction or early-warning telemetry.')
 online=st.checkbox('Fetch current provider data',True)
 auto=st.checkbox('Automatically refresh visible dashboard every 60 seconds',True)
 hours=st.selectbox('Time window (ending now)',[1,24,168,720] if region=='Chikkamagaluru' else [1,24,168],index=3 if region=='Chikkamagaluru' else 1,format_func=lambda x:{1:'Past hour',24:'Past 24 hours',168:'Past 7 days',720:'Past 30 days'}[x])
 minimum=st.slider('Minimum reported magnitude',-1.,9.,0.,.5)
 radius=st.slider('Radius around Chikkamagaluru city (km)',25,200,200,25) if region=='Chikkamagaluru' else 200
 if region=='Peru':st.caption('Geographic study window: 20°S–2°N, 84°W–67°W, including nearby offshore and neighboring events. Latitude/longitude, not country ownership.')
 if region=='Chikkamagaluru':st.caption('Reference center 13.32°N, 75.77°E. USGS and NCS solutions are separate; small local events may be absent from either catalogue.')
 @st.fragment(run_every='60s' if auto else None)
 def monitor():
  st.button('Refresh view now',help='Provider requests obey shared server TTL (USGS global 60 s; regional USGS/NCS 300 s).')
  at=e.now();st.caption('View refreshed: '+e.iso(at)+' UTC · '+at.astimezone(e.IST).strftime('%Y-%m-%d %H:%M:%S')+' IST')
  keys=['local_usgs','ncs'] if region=='Chikkamagaluru' else ['global'];rows=[];packets=[]
  for key in keys:
   obj,mode,error=store().get(key,online);packets.append((obj,mode))
   q=e.filter_events(obj,region,hours,minimum,radius,at);rows.extend(q)
   c1,c2=st.columns([1,3]);c1.metric(('NCS' if key=='ncs' else 'USGS')+' reports',len(q));c2.write(mode+' · '+e.freshness(obj,at))
   if error:c2.warning('Provider fetch failed; last validated snapshot retained if available.')
   if obj:
    c2.caption('Retrieved '+obj['retrieved_utc']+' • Provider generated '+str(obj['provider_generated_utc'] or 'not supplied')+' • '+obj['coverage'])
   else:c2.error('No data available from this source.')
  rows.sort(key=lambda x:x['time_utc'],reverse=True)
  if rows:
   last=rows[0];st.info(f"Latest displayed report: M {last['mag']} ({last['mag_type']}) · {last['place']} · {last['source']} · {last['time_utc']}")
  else:st.warning('No matching reports in this filtered catalogue. Not confirmation of zero seismicity.')
  plot_events(rows,region,radius)
  if rows:
   d=pd.DataFrame(rows);d['time_ist']=pd.to_datetime(d.time_utc,format='mixed',utc=True).dt.tz_convert('Asia/Kolkata').dt.strftime('%Y-%m-%d %H:%M:%S IST')
   cols=['source','time_utc','time_ist','mag','mag_type','depth_km','lat','lon','place','status','id','url']+(['distance_km'] if region=='Chikkamagaluru' else [])
   st.dataframe(d[cols],hide_index=True,column_config={'url':st.column_config.LinkColumn('Official event report'),'mag':'Magnitude','time_utc':'Origin time UTC'},height=420)
   st.download_button('Export displayed reports CSV',d[cols].to_csv(index=False),region.lower()+'_earthquakes.csv','text/csv')
   # Export the exact displayed selection rather than re-querying different filters.
   k,doc=kml.doc(region+' filtered earthquake reports','Reported agency solutions, not warnings; timestamps from catalogue.')
   for r in rows:kml.point(doc,f"M {r['mag']} · {r['place']}",r['lon'],r['lat'],f"{r['source']} {r['mag_type']}; depth {r['depth_km']} km; {r['url']}",r['time_utc'])
   st.download_button('Export displayed reports KML',kml.xml(k),region.lower()+'_earthquakes.kml','application/vnd.google-earth.kml+xml')
  st.caption('Magnitudes of different types are not directly interchangeable. Reports can be revised. No casualties, risk forecast or automatic warning inferred; use official authorities.')
 monitor()
 st.markdown('[USGS feed documentation](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php) • [Official NCS recent earthquakes](https://riseq.seismo.gov.in/riseq/earthquake/recent_earthquake) • [NCS India](https://seismo.gov.in/)')
@lru_cache(maxsize=1)
def geo():
 d=json.loads((e.ARCH/'regional_boundaries.geojson').read_text());return d['features']
def outline(ax,geom,c,lw,style='-'):
 typ=geom['type']
 if typ=='Polygon':
  for q in geom['coordinates'][:1]:
   q=np.asarray(q);ax.plot(q[:,0],q[:,1],color=c,lw=lw,ls=style)
 elif typ=='MultiPolygon':
  for p in geom['coordinates']:outline(ax,{'type':'Polygon','coordinates':p},c,lw,style)
 elif typ=='GeometryCollection':
  for p in geom['geometries']:outline(ax,p,c,lw,style)
def glacier_map(d):
 fig,ax=plt.subplots(figsize=(11,6),layout='constrained');ax.set_facecolor('#edf2f4')
 for f in geo():
  kind=f['properties']['kind']
  if kind=='map_unit':outline(ax,f['geometry'],'#8797a0',.6)
  elif kind=='disputed':outline(ax,f['geometry'],'#c58649',.7,'--')
 if len(d):
  z=ax.scatter(d.cenlon,d.cenlat,c=np.log10(d.area_km2),s=3 if len(d)>10000 else 9,cmap='viridis',vmin=-2,vmax=3,alpha=.75,rasterized=True)
  fig.colorbar(z,ax=ax,label='log10 glacier area (km²)',shrink=.8)
  if len(d)<10000:
   ax.set(xlim=(max(65,d.cenlon.min()-1),min(105,d.cenlon.max()+1)),ylim=(max(25,d.cenlat.min()-1),min(47,d.cenlat.max()+1)))
  else:ax.set(xlim=(65,105),ylim=(25,47))
 else:ax.set(xlim=(65,105),ylim=(25,47))
 ax.set(xlabel='Longitude (°E)',ylabel='Latitude (°N)',title='RGI 7.0 glacier centroids · disputed areas dashed');ax.grid(alpha=.16);st.pyplot(fig);plt.close(fig)
def glacier_page(mode):
 st.title({'all':'Himalayan & High Mountain Asia glacier inventory','india':'Indian Himalayan glacier inventory','atlas':'Regional Himalayan glacier atlas'}[mode])
 st.caption('RGI 7.0 • approximately year 2000 reference outlines/attributes • not a live glacier condition map')
 d,m=g.load();scopes=['All inventory regions']+g.COUNTRIES+list(g.SPECIAL)
 scope='India' if mode=='india' else st.selectbox('Mapped geographic / administrative filter',scopes)
 if mode=='india':province=st.selectbox('Indian Himalayan state / union territory',['All']+g.INDIA)
 else:
  prov=sorted(g.select(d,scope).admin_region.unique())
  province=st.selectbox('State / province / regional subdivision',['All']+prov)
 regions=st.multiselect('RGI first-order regions',list(g.REGIONS),default=list(g.REGIONS),format_func=lambda k:k+' — '+g.REGIONS[k])
 minimum=st.number_input('Minimum area (km²)',min_value=0.,value=0.,step=.01,format='%.3f')
 max_area=st.number_input('Maximum area (km²)',min_value=0.,value=float(d.area_km2.max())+1.,step=1.)
 query=st.text_input('Search glacier name, RGI ID or GLIMS ID')
 f=g.select(d,scope,regions,province,minimum,max_area,query) if regions else d.iloc[:0]
 c=st.columns(3);c[0].metric('Inventory records',f'{len(f):,}');c[1].metric('Sum of glacier areas',f'{f.area_km2.sum():,.2f} km²');c[2].metric('Non-empty provider name field',f'{(f.glac_name!="").sum():,}')
 st.caption('Source name field may contain an identifier rather than a common name; unnamed records retain unique RGI IDs. Area is full glacier area assigned by centroid, not area within a boundary.')
 if f.empty:st.info('No records in this dataset/filter. This is not a guarantee that no ice exists today.')
 glacier_map(f)
 left,right=st.columns(2)
 left.dataframe(g.summary(f,'area_band'),hide_index=True)
 right.dataframe(g.summary(f,'admin_region' if mode=='india' else 'admin_country'),hide_index=True)
 if mode=='atlas':
  st.subheader('Disputed-area catalogue tags');st.dataframe(g.summary(f[f.disputed_area!=''],'disputed_area'),hide_index=True)
  st.caption('Natural Earth administrative/disputed source tags, not legal or sovereign determinations. Pakistan-administered and China-administered labels do not imply recognition. India/China and other disputed overlaps are not duplicated.')
 st.subheader('Searchable glacier register')
 page_size=st.selectbox('Rows per table page',[100,500,1000],index=0);pages=max(1,(len(f)+page_size-1)//page_size)
 page=st.number_input('Table page',1,pages,1,key='glacier_table_page_'+str(pages))
 q=f.sort_values('area_km2',ascending=False).iloc[(page-1)*page_size:page*page_size].copy();q['display_name']=g.display_names(q)
 st.dataframe(q[['rgi_id','display_name','glims_id','area_km2','cenlat','cenlon','zmin_m','zmax_m','zmed_m','src_date','admin_country','admin_region','disputed_area','area_band']],hide_index=True,height=480)
 st.download_button('Download all filtered glacier records CSV',f.to_csv(index=False),'rgi7_filtered.csv','text/csv')
 if st.button('Prepare filtered Google Earth KMZ'):
  st.download_button('Save glacier centroids KMZ',kml.glacier_kmz(f,'RGI7 selected glacier centroids'),'rgi7_filtered.kmz','application/vnd.google-earth.kmz')
 st.caption('The three full RGI regions are broader than the Himalayan range (include Pamir, Tian Shan, Tibetan Plateau and Karakoram). Inventory coverage, date, minimum size and centroid assignment limit interpretation. Bangladesh has no matching records if count is zero.')
 st.markdown('[RGI 7.0 source and DOI](https://doi.org/10.5067/F6JMOVY5NAVZ) • [RGI user guide](https://rgidata.org/user_guide/) • [Natural Earth](https://www.naturalearthdata.com/)')
 with st.expander('Dataset provenance'):st.json(m)

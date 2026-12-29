"""Regional exploration without WebGL, no source mixing or invented warnings."""
import json
from datetime import datetime,timezone
from functools import lru_cache
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import streamlit as st
from . import providers as p,regions as r,analysis as a
@lru_cache(maxsize=1)
def coast():
 d=json.loads((p.ARCH/'coastlines.geojson').read_text());out=[]
 for f in d['features']:
  g=f['geometry'];out.extend([g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else [])
 return [np.asarray(q) for q in out]
def boundaries(ax,geom,color='#283b49'):
 if geom.geom_type=='Polygon':
  xx,yy=geom.exterior.xy;ax.plot(xx,yy,color=color,lw=.9,zorder=6)
 elif hasattr(geom,'geoms'):
  for part in geom.geoms:boundaries(ax,part,color)
def basemap(ax,region,show_sites=True):
 w,e,s,n=r.bounds(region);ax.set(xlim=(w,e),ylim=(s,n),xlabel='Longitude (°E)',ylabel='Latitude (°N)')
 ax.set_facecolor('#e5edf0')
 for q in coast():ax.plot(q[:,0],q[:,1],color='#607784',lw=.65,zorder=4)
 boundaries(ax,a.geography()[region]);ax.grid(alpha=.15)
 if show_sites:
  for name,y,x in r.sites(region):
   if w<=x<=e and s<=y<=n:
    ax.scatter(x,y,s=12,c='#172b39',edgecolors='white',linewidths=.5,zorder=7)
    if region!=r.ALL:ax.annotate(name,(x,y),xytext=(4,4),textcoords='offset points',fontsize=7,zorder=8,clip_on=True,bbox=dict(facecolor='white',alpha=.8,edgecolor='none',pad=1))
def draw(ax,o,key,region,lead=24,current_time=None,land_only=False,sites=True):
 label,unit,cm,lo,hi,_=a.FIELDS[key];yy,xx,z,uv,valid=a.field(o,key,region,lead,current_time,land_only);basemap(ax,region,sites)
 if key=='current':
  d=a.sample_table(o,key,region,lead,current_time)
  im=ax.scatter(d.longitude,d.latitude,c=d.value,s=32,cmap=cm,vmin=lo,vmax=hi,zorder=3)
  ax.quiver(d.longitude,d.latitude,d.east_m_s,d.north_m_s,color='#193447',scale=18,width=.004,zorder=5)
 else:
  im=ax.pcolormesh(xx,yy,np.ma.masked_invalid(z),cmap=cm,vmin=lo,vmax=hi,shading='nearest',rasterized=True)
  if uv:
   step=max(1,int(max(z.shape)/22));x,y=np.meshgrid(xx[::step],yy[::step]);ax.quiver(x,y,uv[0][::step,::step],uv[1][::step,::step],color='white',edgecolors='#334155',linewidth=.3,scale=190,width=.003,zorder=5)
 ax.set_title(f'{label} · {valid[:16].replace("T"," ")}'+(' UTC' if 'T' in valid else ''),fontsize=11)
 return im
def map_plot(o,key,region,lead,current_time,land_only):
 fig,ax=plt.subplots(figsize=(10,6.3),layout='constrained');im=draw(ax,o,key,region,lead,current_time,land_only);fig.colorbar(im,ax=ax,label=a.FIELDS[key][0]+' ('+a.FIELDS[key][1]+')',shrink=.82,extend='both');return fig
def show(fig):st.pyplot(fig);plt.close(fig)
def source(o,mode):
 st.caption(f"{mode} · {o['valid_through']} · {o['definition']}")
 with st.expander('Provider provenance and timestamps'):
  st.write(o['citation'])
  if o.get('init_utc'):st.write('Initialization UTC: '+o['init_utc'])
  for k,v in o['sources'].items():st.write(k+' — '+v['url']);st.caption('SHA-256 '+v['sha256']+' · processed '+v['retrieved_utc'])
def download(label,data,filename,mime):
 st.download_button(label,data,filename,mime)
def load_all():
 try:return {k:p.load(k) for k in ('atmos','wave','sst','currents','cyclones')}
 except (OSError,ValueError,KeyError) as e:
  st.error('Missing or invalid provider snapshot. Upload data/coastal_v10s/archive/. '+str(e));st.stop()
def region_page(region,all_data):
 snapshots={k:v[0] for k,v in all_data.items()};tabs=st.tabs(['Weather & marine map','Coastal locations','Historical cyclone tracks','Data & Google Earth'])
 with tabs[0]:
  key=st.selectbox('Scientific layer',list(a.FIELDS),format_func=lambda k:a.FIELDS[k][0])
  dataset=a.FIELDS[key][-1];o,mode=all_data[dataset]
  leads=[24,48] if key=='rain' else list(p.LEADS)
  lead=st.select_slider('Forecast lead (hours from initialization)',options=leads,value=24) if dataset in ('atmos','wave') else 24
  current_time=st.selectbox('Current model valid time (UTC)',sorted(o['frames'])) if key=='current' else None
  land_only=st.checkbox('Restrict atmospheric grid centers to the selected administrative polygon',value=False) if dataset=='atmos' else False
  if key=='rain':st.caption(f'Accumulation starts {o["init_utc"]}; f{lead:03} total liquid-water equivalent. Not hourly intensity.')
  if key=='current':st.caption('Displayed dots/arrows use actual model sea-cell coordinates. Sparse 1° requested sampling; no interpolation, no navigation use.')
  d=a.sample_table(o,key,region,lead,current_time,land_only);q=a.summary(d);cols=st.columns(3);cols[0].metric('Valid samples',q['samples']);cols[1].metric('Sample mean','—' if q['mean'] is None else f'{q["mean"]:.2f} {a.FIELDS[key][1]}');cols[2].metric('Maximum sampled value','—' if q['max'] is None else f'{q["max"]:.2f} {a.FIELDS[key][1]}')
  if d.empty:st.warning('No valid grid centers for this selection. Try the full study window.')
  show(map_plot(o,key,region,lead,current_time,land_only));source(o,mode)
  download('Download displayed samples CSV',d.to_csv(index=False).encode(),r.slug(region)+'_'+key+'.csv','text/csv')
 with tabs[1]:
  st.caption('Nearest available modeled/analysis grid center, not station measurements. Maximum sampling distances: atmosphere 45 km; wave/SST 100 km; sparse currents 160 km. No match stays blank. Independent provider timestamps.')
  lead2=st.select_slider('Coastal sample model forecast lead',options=list(p.LEADS),value=24,key='site_lead')
  ct=st.selectbox('Coastal sample current valid time',sorted(snapshots['currents']['frames']),key='site_current')
  dd=a.site_table(snapshots,region,lead2,ct)
  site=st.selectbox('Coastal reference location',['All locations']+[q[0] for q in r.sites(region)])
  dd=dd if site=='All locations' else dd[dd.site==site]
  st.dataframe(dd.round(3),hide_index=True,use_container_width=True)
  download('Download coastal location samples CSV',dd.to_csv(index=False).encode(),r.slug(region)+'_site_samples.csv','text/csv')
 with tabs[2]:
  o,mode=all_data['cyclones'];last=int(o['valid_through'][:4]);yrs=st.slider('Archive years',1980,last,(max(1980,last-10),last))
  d=a.tracks(o,region,*yrs);c1,c2=st.columns(2);c1.metric('Reported track points',len(d));c2.metric('Distinct archive storm IDs',d.sid.nunique())
  fig,ax=plt.subplots(figsize=(9,6),layout='constrained');basemap(ax,region)
  # Points only inside window; no artificial gap-bridging or inferred landfall.
  ax.scatter(d.longitude,d.latitude,c=d.season,cmap='plasma',s=8,alpha=.7,zorder=3);ax.set_title('IBTrACS track-point archive · selected years');show(fig)
  st.caption('Geographic points in the study window, not a landfall classification, hazard probability, live detection or forecast.')
  st.dataframe(d[['sid','season','name','utc','latitude','longitude','track_type','wmo_wind_kt','wmo_agency']].tail(100),hide_index=True)
  source(o,mode);download('Download archive subset CSV',d.to_csv(index=False).encode(),r.slug(region)+'_ibtracs.csv','text/csv')
 with tabs[3]:
  data=[{'provider':k,'snapshot':mode,'provider date':o['valid_through'],'init UTC':o.get('init_utc','not supplied'),'valid end':max((f['valid'] for f in o['frames'].values()),default='') if k in ('atmos','wave') else max(o['frames']) if k=='currents' else o['valid_through']} for k,(o,mode) in all_data.items()]
  for item in data:
   if item['provider'] in ('atmos','wave','currents'):
    horizon=datetime.fromisoformat(item['valid end'].replace('Z','+00:00'))
    item['horizon status']='expired' if horizon<datetime.now(timezone.utc) else 'has future valid time'
   else:item['horizon status']='dated analysis/archive'
  st.dataframe(data,hide_index=True);st.caption('Independent provider clocks. Archive snapshots do not become live merely because the page refreshes. Forecast horizon can expire.')
  status=p.DATA/'refresh_status.json'
  if status.exists():
   try:st.json(json.loads(status.read_text()))
   except (ValueError,OSError):st.warning('Refresh log unavailable')
  for fn in (r.slug(region)+'.kmz','local_index.kml','live_network.kml'):
   f=p.ROOT/'google_earth/coastal_v10s'/fn
   if f.is_file():download('Download '+fn,f.read_bytes(),fn,'application/vnd.google-earth.kmz' if fn.endswith('.kmz') else 'application/vnd.google-earth.kml+xml')
  st.caption('Boundaries: geoBoundaries gbOpen IND ADM1, DataMeet India community, CC BY 2.5 IN; simplified 2011 reference geography. Coastline: Natural Earth (public domain). Study windows and sites are illustrative, not an official boundary or gauge network.')
  st.link_button('IMD official weather warnings','https://mausam.imd.gov.in/')
  st.link_button('RSMC New Delhi official cyclone advisories','https://rsmcnewdelhi.imd.gov.in/')
  st.link_button('INCOIS ocean state forecasts','https://incois.gov.in/site/services/osf.jsp')
def page(n):
 st.title(r.TITLES[n]);st.caption('COASTAL-V1.0S · provider-based coastal science · CPU-rendered maps')
 st.warning('Scientific exploration only. Not an official storm, flood, inundation, port or navigation warning. Regional rectangles may overlap other jurisdictions and include open ocean.')
 data=load_all()
 if n==607:
  region=st.selectbox('Coastal study region',[r.ALL]+list(r.REGIONS),index=0)
  st.caption('Includes nine coastal states, the two island territories, Puducherry, and Daman/Diu coastal areas.')
 else:region=list(r.REGIONS)[n-596]
 region_page(region,data)

"""CPU-rendered Streamlit application with original scientific dashboard layout."""
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from . import ARCH,LATEST,GE
from . import basins as b, providers as p,export as e
import json
@st.cache_data(ttl=300,show_spinner=False)
def cached_summary(ids):return b.summary(ids)
@st.cache_data(ttl=300,show_spinner=False)
def cached_glaciers(ids):return b.inventory(ids)
@st.cache_data(ttl=300,show_spinner=False)
def cached_rain(ids,days):return p.rain_stats(ids,days)
def draw_outline(ax,g,color='#bc5f1d',width=1.2,fill=False):
 if g.geom_type=='Polygon':
  xx,yy=g.exterior.xy;ax.plot(xx,yy,color=color,lw=width)
  if fill:ax.fill(xx,yy,color=color,alpha=.09)
  for h in g.interiors:ax.plot(*h.xy,color=color,lw=.5)
 else:
  for x in g.geoms:draw_outline(ax,x,color,width,fill)
def map_fig(ids,glaciers=None,raster=None,points=True,wide=False):
 refs=b.references();fig,ax=plt.subplots(figsize=(10,6),layout='constrained')
 ax.set_facecolor('#e6eef0')
 if raster is not None:
  x,y,a,cmap,unit,vmax=raster;dx=(x[1]-x[0])/2;dy=abs(y[0]-y[1])/2
  image=ax.imshow(a,extent=[x[0]-dx,x[-1]+dx,y[-1]-dy,y[0]+dy],origin='upper',cmap=cmap,vmin=0,vmax=vmax,interpolation='nearest',alpha=.88)
  fig.colorbar(image,ax=ax,label=unit,shrink=.72,extend='max')
 for i,k in enumerate(ids):
  prop,g=refs[k];draw_outline(ax,g.simplify(.003,preserve_topology=True),color=('#b44d13','#2b687b','#4e7541','#653d8f')[i%4],width=1.35,fill=raster is None)
  if points:
   ax.scatter(prop['lon'],prop['lat'],marker='^',color='#27394b',s=24,zorder=4)
   ax.annotate(prop['name'],(prop['lon'],prop['lat']),fontsize=7,xytext=(4,4),textcoords='offset points')
 if glaciers is not None and len(glaciers):ax.scatter(glaciers.cenlon,glaciers.cenlat,s=1,alpha=.4,color='#137da2',label='RGI7 reference centroid',rasterized=True)
 xmin,ymin,xmax,ymax=b.union(ids,refs).bounds
 pad=.7
 if wide:xmin,ymin,xmax,ymax=55,15,105,40;pad=0
 ax.set(xlim=(xmin-pad,xmax+pad),ylim=(ymin-pad,ymax+pad),xlabel='Longitude (°E)',ylabel='Latitude (°N)')
 ax.set_aspect(1/max(.6,np.cos(np.deg2rad((ymin+ymax)/2))))
 ax.grid(alpha=.2)
 if glaciers is not None and len(glaciers):ax.legend(loc='lower left',fontsize=8)
 return fig
def display(fig):st.pyplot(fig);plt.close(fig)
def base(title):
 st.title(title);st.caption('GLACIER-LIVE-V1.0D · Himalayan water resources · source-dated reference and models')
 st.warning('Research visualization only: not a flood warning, water allocation tool or operational dam-control model. Reference basin boundaries are hydrological, not administrative or political boundaries.')
def basin_panel(ids):
 ids=tuple(ids);s=cached_summary(ids);g=cached_glaciers(ids)
 c=st.columns(3);c[0].metric('Study catchments',len(ids));c[1].metric('Unique RGI7 glacier centroids',f'{len(g):,}');c[2].metric('Reference whole-glacier area',f'{g.area_km2.sum():,.1f} km²')
 st.caption('HydroBASINS v1c, level 6. Reverse NEXT_DOWN links, excluding virtual terminal endorheic links. Approximate geographic anchors choose source sub-basins, whose downstream endpoints are not the stated local gauge. RGI7 roughly year-2000 inventory; whole-glacier areas assigned by centroid; not clipped area or current ice extent.')
 display(map_fig(ids,g))
 st.dataframe(s,hide_index=True,use_container_width=True)
 st.download_button('Download catchment statistics CSV',s.to_csv(index=False),'basin_reference_statistics.csv','text/csv')
 st.download_button('Download selected Google Earth KMZ',e.basin_kmz(ids),'himalayan_catchments.kmz','application/vnd.google-earth.kmz')
 if len(g):
  name=st.text_input('Search reference glacier ID or name')
  if name.strip():
   g=g[g.rgi_id.str.contains(name,case=False,regex=False)|g.glac_name.fillna('').str.contains(name,case=False,regex=False)]
  st.dataframe(g[['rgi_id','glac_name','cenlat','cenlon','area_km2','src_date']].head(500),hide_index=True,use_container_width=True)
  st.download_button('Download selected unique glacier inventory CSV',g.to_csv(index=False),'basin_glacier_inventory.csv','text/csv')
def river_panel(ids,historical=False):
 try:r,location=p.load_river(historical)
 except FileNotFoundError as exc:st.warning(str(exc));return
 frame=p.river_history(ids,r)
 if frame.empty:st.info('No GloFAS open-river grid is assigned to a closed lake catchment.');return
 st.caption(f"GloFAS via Open-Meteo | {location} | retrieved {r['retrieved_utc']} | data dates {frame.date.min()} – {frame.date.max()} UTC. Future dates relative to retrieval day are forecasts.")
 st.warning('Returned values are model grid samples, not station readings or representative basin outflow. Selected the highest July 2025 three-day mean among nearby candidate cells whose centres are in the study catchment, so high-flow selection bias exists. No independent channel or gauge match. No flood threshold or runoff inferred from a single grid.')
 frame['date']=pd.to_datetime(frame.date);fig,ax=plt.subplots(figsize=(10,3.4),layout='constrained')
 for bid,f in frame.groupby('basin_id'):
  ax.plot(f.date,f.river_discharge_m3s,marker='.',label=bid)
 if not historical:
  ax.axvline(pd.Timestamp(r['retrieved_utc'][:10]),ls='--',color='#777',label='retrieval date UTC')
 ax.set_ylabel('Model discharge (m³/s)');ax.legend(fontsize=7,ncol=3);ax.grid(alpha=.2);display(fig)
 st.dataframe(frame,hide_index=True,use_container_width=True)
 with st.expander('Grid-selection evidence and approximate anchor coordinates'):
  st.write({k: {a:v for a,v in p.SELECTION['selected'][k].items() if a!='candidates'} for k in ids if k in p.SELECTION['selected']})
 st.download_button('Download modeled grid series CSV',frame.to_csv(index=False),'modeled_river_grids.csv','text/csv')
def choose_ids(default=None):
 refs=b.references();return st.multiselect('Study catchments',list(refs),default=default or ['indus','ganga','brahmaputra'],format_func=lambda k:refs[k][0]['name'])
def basin_page(key,title):
 base(title);ids=b.GROUPS[key];basin_panel(ids)
 st.subheader('Modeled discharge grid samples');river_panel(ids)
def snow_panel(ids):
 r,where=p.load_snow();st.caption(f"NOAA GFS f000 00:00 UTC | {r['valid_date']} | {r['resolution_deg']}° grid | {where} | retrieved {r['retrieved_utc']}. Modeled SWE in mm water equivalent, not snow depth or total glacier water storage.")
 fld=st.radio('Snow variable',['swe','depth'],format_func=lambda k:'Snow water equivalent (mm)' if k=='swe' else 'Snow depth (m)',horizontal=True)
 a=np.asarray(r['fields'][fld],float);limit=500 if fld=='swe' else 2
 display(map_fig(ids,raster=(r['lon'],r['lat'],a,'Blues','mm water equivalent' if fld=='swe' else 'm snow depth',limit)))
 table=p.snow_stats(ids,r)
 st.caption('Area-weighted sample of valid model-cell centres inside catchments; not a distributed hydrological integration. Small catchments can have few grid cells.')
 st.dataframe(table,hide_index=True,use_container_width=True)
 st.download_button('SWE sample statistics CSV',table.to_csv(index=False),'swe_sample_statistics.csv','text/csv')
 st.download_button('SWE Google Earth KMZ',e.snow_kmz(r),'snow_water_equivalent.kmz','application/vnd.google-earth.kmz')
def snow_page():
 base('Himalayan snow-water equivalent monitoring');ids=choose_ids()
 if ids:snow_panel(ids)
def rainfall_panel(ids):
 files=p.available_precip()
 if not files:st.warning('No valid rainfall archive');return
 days=tuple(sorted(files));day=st.select_slider('CHIRPS published daily rainfall',options=list(days),value=days[-1])
 m,x,y,a=p.load_precip_file(files[day]);st.caption(m['product']+' | '+day+' | source final product, released monthly after a publication lag; not a realtime satellite scan. High-elevation precipitation and snowfall are uncertain.')
 display(map_fig(ids,raster=(x,y,a,'YlGnBu','mm/day',100)))
 d=cached_rain(tuple(ids),days)
 st.caption('Cos(latitude) area-weighted cell-centre average. No-data excluded, coverage reported. CHIRPS is rainfall, not direct melt/runoff or snowfall-water-equivalent.')
 st.dataframe(d,hide_index=True,use_container_width=True)
 rainfall=d.pivot(index='date',columns='basin_id',values='precip_mm_day')
 st.line_chart(rainfall)
 st.download_button('Download basin rainfall stats CSV',d.to_csv(index=False),'basin_rainfall.csv','text/csv')
 st.download_button('Download displayed rainfall KMZ',e.rain_kmz(day),'satellite_rainfall.kmz')
def rain_page():
 base('Satellite precipitation and river-discharge model comparison')
 ids=choose_ids()
 if not ids:return
 rainfall_panel(ids)
 st.subheader('Date-aligned July 2025 monsoon archive');river_panel(ids,historical=True)
 r,_=p.load_river(True)
 days=tuple(d for d in sorted(p.available_precip()) if '2025-07-14'<=d<='2025-07-16')
 merged=cached_rain(tuple(ids),days).merge(p.river_history(ids,r),on=['basin_id','date'],how='left')
 st.caption('Matched calendar date labels only. CHIRPS dates are assigned during daily partitioning and may not represent a uniform observation window. Not hydrological routing, forecast validation, rainfall-to-runoff conversion or attribution; no lag modeled.')
 st.dataframe(merged,hide_index=True,use_container_width=True)
 st.download_button('Download date-aligned comparison CSV',merged.to_csv(index=False),'rain_and_grid_discharge.csv','text/csv')
def integrated():
 base('Integrated Himalayan glacier-fed water resources')
 ids=choose_ids()
 if not ids:return
 tabs=st.tabs(['Catchments & glaciers','Snow','Rainfall','River grid discharge','Provider status & Google Earth'])
 with tabs[0]:basin_panel(ids)
 with tabs[1]:snow_panel(ids)
 with tabs[2]:rainfall_panel(ids)
 with tabs[3]:river_panel(ids)
 with tabs[4]:
  st.markdown('**Source servers**')
  st.markdown('- [HydroBASINS](https://www.hydrosheds.org/products/hydrobasins) · fixed reference\n- [RGI 7.0](https://doi.org/10.5067/F6JMOVY5NAVZ) · reference inventory\n- [NOAA GFS AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · daily snow analysis\n- [CHIRPS v3](https://chc.ucsb.edu/data/chirps3) · final daily rainfall, publication lag\n- [Open-Meteo Flood API](https://open-meteo.com/en/docs/flood-api) · GloFAS model')
  status=LATEST/'status.json'
  if status.exists():st.json(json.loads(status.read_text()))
  else:st.info('Bundled provider archives; run the GitHub Actions workflow to refresh.')
  st.json(json.loads((ARCH/'basin_provenance.json').read_text()))
  st.download_button('Download remote Google Earth network links',e.network(True),'network_links_remote.kml','application/vnd.google-earth.kml+xml')
  st.download_button('Download local study catchment KMZ',e.basin_kmz(ids),'himalayan_basins.kmz')

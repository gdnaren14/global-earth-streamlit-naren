"""Streamlit pages for global and Himalayan glacier research."""
import json,io,math,tempfile,os
from pathlib import Path
from datetime import date
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import shape
from . import ARCH,GE
from . import inventory as inv,catalog,velocity,kml,science

@st.cache_data(show_spinner=False)
def inventory_data():return inv.load()[0]

def savefig(fig):
 st.pyplot(fig);plt.close(fig)
def draw_geometry(ax,g,color='#587084',alpha=.75,width=.5):
 if g.geom_type=='Polygon':
  x,y=g.exterior.xy;ax.plot(x,y,color=color,alpha=alpha,lw=width)
 elif g.geom_type=='LineString':
  x,y=g.xy;ax.plot(x,y,color=color,alpha=alpha,lw=width)
 elif g.geom_type=='Point':ax.scatter([g.x],[g.y],s=5,c=color,alpha=alpha)
 elif hasattr(g,'geoms'):
  for i in g.geoms:draw_geometry(ax,i,color,alpha,width)
def base_map(bounds=None,regional=False):
 fig,ax=plt.subplots(figsize=(10.8,5.5),layout='constrained')
 ax.set_facecolor('#e6f0f8')
 for f in json.loads((ARCH/'world_coastlines.geojson').read_text())['features']:draw_geometry(ax,shape(f['geometry']))
 if regional:
  for f in json.loads((ARCH/'regional_boundaries.geojson').read_text())['features']:
   if f['properties']['kind'] in ('admin1','disputed'):draw_geometry(ax,shape(f['geometry']),'#b3a18f',.5,.35)
 if bounds:w,s,e,n=bounds;ax.set(xlim=(w,e),ylim=(s,n))
 else:ax.set(xlim=(-180,180),ylim=(-90,90))
 ax.set(xlabel='Longitude (°E)',ylabel='Latitude (°N)');ax.grid(alpha=.18)
 return fig,ax
def show_table(d,caption=''):
 if caption:st.caption(caption)
 n=len(d)
 if not n:st.info('No matching records for these filters.');return
 page=st.number_input('Table page (100 records)',min_value=1,max_value=max(1,math.ceil(n/100)),value=1,step=1)
 st.dataframe(d.iloc[(page-1)*100:page*100],hide_index=True,use_container_width=True)
 st.download_button('Download all filtered rows (CSV)',d.to_csv(index=False).encode(),file_name='filtered_glaciers.csv',mime='text/csv')
def inventory_page(mode):
 names={'global':'Global glacier inventory','hma':'Himalayan & High Mountain Asia inventory','admin':'Indian Himalayan states & regional atlas'}
 st.title(names[mode]);st.caption('RGI 7 (reference inventory, approximately year 2000); centroids and attributes, not live outlines. Broader High Mountain Asia includes Pamir and Tian Shan.')
 d=inventory_data();region=list(inv.REGIONS) if mode=='global' else list(inv.HMA)
 chosen=st.multiselect('RGI first-order region',region,default=region,format_func=lambda x:f'{x} — {inv.REGIONS[x]}')
 scope='All';province='All'
 if mode!='global':
  scope=st.selectbox('Geographic map-source grouping',['All']+inv.COUNTRIES+list(inv.SPECIAL),index=1 if mode=='admin' else 0)
  if scope=='India':province=st.selectbox('Indian state / UT',['All']+inv.INDIA)
  elif scope=='China':province=st.selectbox('Map-source province',['All']+sorted(x for x in d[d.admin_country==scope].admin_region.unique() if x))
  st.caption('Centroid assignment from Natural Earth map units, not sovereignty, border-intersected glacier area or official district/state totals. Bangladesh has zero records in this reference subset; that is not a survey of modern ice.')
 query=st.text_input('Glacier name, RGI ID or GLIMS ID');st.caption('Unnamed records retain their provider IDs. A missing name match does not establish glacier absence.')
 coord_search=st.checkbox('Search by centroid distance instead / additionally')
 if coord_search:
  x,y,z=st.columns(3);lat=x.number_input('Search latitude',-90.,90.,30.9);lon=y.number_input('Search longitude',-180.,180.,79.1);radius=z.number_input('Radius (km)',1.,500.,30.)
 size=st.selectbox('Glacier area category',['All sizes','Under 0.1 km²','0.1 to <1 km²','1 to <10 km²','10 to <100 km²','100 km² or larger'])
 bands={'All sizes':(0,None),'Under 0.1 km²':(0,.1),'0.1 to <1 km²':(.1,1),'1 to <10 km²':(1,10),'10 to <100 km²':(10,100),'100 km² or larger':(100,None)}
 lo,hi=bands[size];d=inv.select(d,chosen,scope,province,lo,None,query)
 if hi is not None:d=d[d.area_km2<hi]
 if coord_search:d=inv.nearby(d,lat,lon,radius)
 a,b=st.columns(2);a.metric('Glacier records',f'{len(d):,}');b.metric('Reference whole-glacier area',f'{d.area_km2.sum():,.1f} km²')
 col='admin_region' if scope=='India' else 'admin_country' if mode!='global' and scope=='All' else 'o1region'
 tab=inv.summary(d,col)
 if not tab.empty:
  if col=='o1region':tab['region']=tab.o1region.map(inv.REGIONS)
  st.dataframe(tab,hide_index=True,use_container_width=True)
 fig,ax=base_map((65,25,105,47) if mode!='global' else None,mode!='global')
 if len(d):
  stride=max(1,math.ceil(len(d)/45000));x=d.iloc[::stride]
  ax.scatter(x.cenlon,x.cenlat,s=2,c=np.log10(x.area_km2),cmap='viridis',alpha=.65,rasterized=True)
  ax.set_title(f'{len(d):,} reference records; {len(x):,} displayed (deterministic decimation)')
 savefig(fig)
 if mode=='global':
  st.caption('Every inventory record is searchable. Google Earth full inventory is split into 19 region files.')
  r=st.selectbox('Download entire region KMZ',list(inv.REGIONS),format_func=lambda x:inv.REGIONS[x])
  path=GE/f'rgi7_region_{r}.kmz'
  if path.exists():st.download_button('Download full selected region (KMZ)',path.read_bytes(),file_name=path.name,mime='application/vnd.google-earth.kmz')
 show_table(d)
 if 0<len(d)<=10000 and st.button('Build filtered KMZ'):
  st.session_state['filtered_glacier_kmz']=kml.inventory(d,'Filtered RGI 7')
  st.session_state['filtered_glacier_ids']=tuple(d.rgi_id)
 if 0<len(d)<=10000 and st.session_state.get('filtered_glacier_ids')==tuple(d.rgi_id):
  st.download_button('Download filtered KMZ',st.session_state['filtered_glacier_kmz'],'filtered_glaciers.kmz')
 elif len(d)>10000:st.caption('Narrow the filter to 10,000 records or fewer for custom KMZ.')
 st.caption('Source: RGI 7.0 Consortium, doi:10.5067/F6JMOVY5NAVZ. Natural Earth map data.')

def mass_page(hma=False):
 st.title('Himalayan annual glacier mass change' if hma else 'Global annual glacier mass change')
 p=inv.wgms('global');st.caption(p['citation']);st.info('Published annual estimates, not real-time measurements. Hydrological year labelled by end year. No direct glacier-specific melt measurement.')
 if not hma:
  region=st.selectbox('WGMS region code',['Global']+sorted(p['regions']))
  d=inv.mass_series(region);metric=st.selectbox('Mass-change units',['gt','mwe'],format_func=lambda x: 'Gigatonnes (Gt)' if x=='gt' else 'Metres water equivalent (m w.e.)')
  fig,ax=plt.subplots(figsize=(10,4),layout='constrained')
  ax.plot(d.year,d[metric],color='#087b9e',lw=1.6);ax.fill_between(d.year,d[metric]-d[metric+'_sigma'],d[metric]+d[metric+'_sigma'],color='#69add0',alpha=.25,label='Provider uncertainty');ax.axhline(0,c='gray',lw=.7);ax.legend();ax.set(xlabel='Hydrological end year',ylabel=metric);savefig(fig)
  st.metric(f'Latest published year {int(d.year.iloc[-1])}',f'{d[metric].iloc[-1]:.3f} {metric}')
  st.dataframe(d,hide_index=True);st.download_button('Download annual series',d.to_csv(index=False),'wgms_annual.csv')
  with st.expander('Global latest published mass-change grid',expanded=True):
   g=pd.DataFrame(p['grid'],columns=p['grid_columns']);fig,ax=base_map()
   c=ax.scatter(g.longitude,g.latitude,c=g.mwe,s=5,marker='s',cmap='RdBu',vmin=-2,vmax=2);fig.colorbar(c,ax=ax,label='m w.e. (colour clipped ±2)');ax.set_title(f"WGMS hydrological end year {p['grid_year']}")
   savefig(fig);st.download_button('Download latest global grid KMZ',kml.mass_grid(g,p['grid_year'],'Global WGMS annual estimates'),'global_mass_grid.kmz')
 else:
  hp=inv.wgms('hma');year=st.slider('Hydrological end year',min(hp['years']),max(hp['years']),max(hp['years']))
  boxes={'Broad HMA grid':None,'Western Himalayan window':catalog.REGIONS['Western Himalaya'],'Karakoram':catalog.REGIONS['Karakoram / Western HMA'],'Central Himalaya':catalog.REGIONS['Central Himalaya'],'Eastern Himalaya':catalog.REGIONS['Eastern Himalaya'],'Tibet interior':catalog.REGIONS['Tibet interior']}
  region=st.selectbox('Geographic study window',list(boxes))
  d=inv.mass_grid(year,boxes[region]);fig,ax=base_map(boxes[region] or (65,25,105,50),True)
  if len(d):
   c=ax.scatter(d.longitude,d.latitude,c=d.mwe,s=24,marker='s',cmap='RdBu',vmin=-2,vmax=2);fig.colorbar(c,ax=ax,label='m w.e. (colour clipped ±2)')
   st.metric('Sum of cell mass change in selected window',f"{d['gt'].sum():.3f} Gt")
  savefig(fig);st.caption('0.5° estimated grid cells; windows overlap, do not add them together. Uncertainties may correlate; no regional uncertainty inferred by summing cell errors.')
  st.dataframe(d,hide_index=True);st.download_button('Download annual grid CSV',d.to_csv(index=False),'wgms_hma_grid.csv');st.download_button('Download grid KMZ',kml.mass_grid(d,year,region),'wgms_hma_grid.kmz')

def catalogue_page(sources,title):
 st.title(title);st.caption('Satellite acquisition metadata — bounded study windows, not current glacier boundaries or pixel-level measurements.')
 data=catalog.load()
 if not data:st.error('No validated catalogue available. Run update_glacier_v10a.py.');return
 regions=st.multiselect('Monitoring window',list(catalog.REGIONS),default=list(catalog.HMA_WINDOWS))
 choice=st.multiselect('Satellite products',sources,default=sources)
 packets=[p for p in data['packets'] if p['region'] in regions and p['source'] in choice]
 df=pd.DataFrame([{k:p.get(k) for k in ['region','source','status','query_start','query_end','retrieved','at_limit']}|{'records':len(p['rows'])} for p in packets])
 if len(df):st.dataframe(df,hide_index=True)
 rows=[dict(r,region=p['region'],source=p['source'],status=p['status'],retrieved=p.get('retrieved')) for p in packets for r in p['rows']]
 st.metric('Catalogue window hits',len(rows));st.caption(f"Snapshot checked UTC: {data['checked']}. Successfully empty queries are not failures. At-limit queries are not complete.")
 fig,ax=base_map((65,25,105,47) if regions and set(regions)<=set(catalog.HMA_WINDOWS) else None,False)
 for r in rows:
  if r['geometry']:draw_geometry(ax,shape(r['geometry']),'#167f9c',.65,.7)
 savefig(fig)
 if rows:
  tab=pd.DataFrame([{k:v for k,v in r.items() if k!='geometry'} for r in rows]);st.dataframe(tab,hide_index=True);st.download_button('Download catalogue CSV',tab.to_csv(index=False),'glacier_catalogue.csv')
  st.download_button('Download footprints KML',kml.catalogue({'packets':packets}),'glacier_catalogue.kml')
  if 'ITS_LIVE velocity' in choice:
   v=[r for r in rows if r['source']=='ITS_LIVE velocity' and r.get('link')]
   if v:
    ids=sorted(set(x['id'] for x in v));i=st.selectbox('Select public ITS_LIVE product ID',ids)
    st.code(f'python scripts/download_glacier_v10a_velocity.py --id "{i}"')
    st.caption('Local dry run; append --execute only for a reviewed download.')
 st.markdown('[Copernicus Browser](https://browser.dataspace.copernicus.eu/) · [NASA Earthdata](https://search.earthdata.nasa.gov/) · [ITS_LIVE](https://its-live.jpl.nasa.gov/)')

def velocity_page():
 st.title('Glacier surface motion — ITS_LIVE');st.caption('Real bundled provider image-pair product. All quality-filtered surface-motion pixels, including possible stable land, water and noise; no glacier outline mask applied. Do not interpret as glacier mean velocity.')
 p,meta=velocity.bundled();st.write(f"Bundled acquisition: {meta['date1']} to {meta['date2']}");st.caption(meta['source_url'])
 upload=st.file_uploader('Optional locally obtained ITS_LIVE image-pair NetCDF',type=['nc'])
 error=st.slider('Maximum provider velocity error (m/year)',10,1000,200,10)
 exclude=st.checkbox('Exclude flagged interpolated pixels',True)
 stride=st.select_slider('Display sampling stride',options=[2,4,8,16],value=4)
 d=None;tmp=None
 try:
  if upload:
   if upload.size>50_000_000:raise ValueError('File exceeds 50 MB')
   with tempfile.NamedTemporaryFile(suffix='.nc',delete=False) as f:f.write(upload.getvalue());tmp=f.name
   p=tmp
  d=velocity.read(p,stride,error,exclude)
 except Exception as ex:st.error(f'Product rejected: {type(ex).__name__}: {ex}');return
 finally:
  if tmp:os.unlink(tmp)
 st.write(f"Image pair: {d['date1']} to {d['date2']} • {d['pair_days']:.2f} days • EPSG:{d['epsg']}")
 st.metric('Valid sampled pixels',f"{int(d['valid'].sum()):,}")
 fig,ax=plt.subplots(figsize=(8,6),layout='constrained')
 if d['valid'].any():
  vmax=max(1,float(np.nanpercentile(d['speed'],98)));a=ax.pcolormesh(d['x'],d['y'],d['speed'],shading='nearest',cmap='magma',vmin=0,vmax=vmax);fig.colorbar(a,ax=ax,label='Annualized m/year (98th percentile colour cap)')
 ax.set(xlabel='Projected x (m)',ylabel='Projected y (m)',aspect='equal');savefig(fig)
 pts=velocity.points(d)
 st.download_button('Download sampled surface-motion KMZ',kml.velocity_sample(pts,{k:d[k] for k in ('date1','date2','source','max_error','exclude_interpolated')}),'surface_motion_sample.kmz');st.caption(d['source'])
 st.caption('Short-baseline motion may be noisy; error threshold is an analyst display filter and not independent validation.')
 with st.expander('Provider catalogue discovery'):
  catalogue_page(['ITS_LIVE velocity'],'ITS_LIVE acquisitions')

def outline_page():
 st.title('Glacier outline and glacial lake area change')
 st.info('Upload manually reviewed WGS84 GeoJSON outlines of the same glacier or lake on two dates. This does not extract polygons from raw imagery and is not a GLOF warning.')
 kind=st.radio('Outline type',['Glacier','Glacial lake'])
 a=st.file_uploader('Earlier Polygon / MultiPolygon GeoJSON',type=['geojson','json'])
 b=st.file_uploader('Later Polygon / MultiPolygon GeoJSON',type=['geojson','json'])
 first=st.date_input('Earlier observation date',date(2020,9,1));last=st.date_input('Later observation date',date(2025,9,1))
 if a and b and st.button('Compare reviewed outlines'):
  try:
   if max(a.size,b.size)>10_000_000:raise ValueError('Each upload must be 10 MB or less')
   j,k=json.loads(a.getvalue()),json.loads(b.getvalue());r=science.compare_area(j,k,first,last)
   st.metric('Net area change',f"{r['net_km2']:.4f} km²",f"{r['percent']:.2f}%");st.json(r)
   fig,ax=plt.subplots(figsize=(8,5),layout='constrained');draw_geometry(ax,science.polygons(j),'#1776b0',1,1.5);draw_geometry(ax,science.polygons(k),'#c54c24',1,1.5);ax.set_aspect('equal');ax.set_title('Earlier blue; later orange');savefig(fig)
   st.download_button('Download area report JSON',json.dumps(r,indent=2),'area_comparison.json')
   st.download_button('Download two dated outlines KMZ',kml.outlines(science.polygons(j),science.polygons(k),first,last),'dated_outlines.kmz')
  except Exception as e:st.error(f'Comparison rejected: {e}')
 st.caption('Area difference is descriptive. Seasonal snow, imagery resolution, digitization, debris-covered ice and co-registration errors can dominate. No risk rating or melt volume inferred.')

def elevation_page():
 st.title('Glacier elevation and thinning observations')
 st.caption('Compare analyst-prepared collocated elevation observations with the same vertical datum. No raw ATL06 processing or glacier mass inference.')
 st.code('site_id,date,height_m,datum\nSITE_A,2020-09-01,5000.0,WGS84 ellipsoid\nSITE_A,2025-09-01,4995.0,WGS84 ellipsoid',language='csv')
 f=st.file_uploader('Reviewed elevation CSV',type=['csv'])
 first=st.date_input('Earlier observation date',date(2020,9,1));last=st.date_input('Later observation date',date(2025,9,1))
 if f and st.button('Compare matched points'):
  try:
   if f.size>10_000_000:raise ValueError('CSV exceeds 10 MB')
   d,r=science.elevations(pd.read_csv(f,dtype={'site_id':str,'datum':str}),first,last)
   st.metric('Median elevation change',f"{r['median_m']:.3f} m");st.json(r);st.dataframe(d,hide_index=True);st.download_button('Download matched comparison CSV',d.to_csv(index=False),'elevation_comparison.csv')
  except Exception as e:st.error(f'Comparison rejected: {e}')
 st.caption('Median/MAD characterize matched values, not formal uncertainty. The user must validate geolocation, time, datum, co-registration, quality flags and terrain conditions.')

def status_page():
 st.title('Glacier monitoring — provider status')
 data=catalog.load()
 if data:
  st.write('Catalogue checked UTC:',data['checked']);packets=data['packets']
  st.metric('Successful provider queries',sum(p['status']=='fetched' for p in packets));st.metric('Retained / unavailable',sum(p['status']!='fetched' for p in packets))
  st.dataframe(pd.DataFrame([{**{k:p.get(k) for k in ('region','source','status','retrieved','at_limit','error')},'records':len(p['rows'])} for p in packets]),hide_index=True)
  st.download_button('Download checked catalogue JSON',json.dumps(data,indent=2),'glacier_catalogue.json')
 else:st.error('No checked catalogue.')
 st.write('RGI 7: fixed reference inventory · WGMS: published annual estimates · ITS_LIVE: acquisition-specific surface-motion observations')
 st.write('Automation: GitHub Actions → Refresh glacier satellite catalogues → Run workflow. Scheduled daily. No raw imagery downloaded by workflow.')
 st.code('python scripts/update_glacier_v10a.py\npython scripts/publish_glacier_v10a.py')
 for name in ('global_glacier_inventory.kml','glacier_satellite_catalogue.kml','glacier_live_network.kml','itslive_actual_surface_motion.kmz','hma_annual_mass_change.kmz','global_annual_mass_change.kmz'):
  p=GE/name
  if p.exists():st.download_button(name,p.read_bytes(),name)
 st.warning('Not a prediction or emergency warning platform. For GLOF and other glacier hazards, consult official national agencies.')

def page(number):
 if number in (710,711,712):inventory_page({710:'global',711:'hma',712:'admin'}[number])
 elif number in (713,714):mass_page(number==714)
 elif number==715:catalogue_page(['Sentinel-2 L2A','Sentinel-1 GRD','Landsat HLS L30'],'Glacier optical and radar acquisitions')
 elif number==716:catalogue_page(['ICESat-2 ATL06'],'ICESat-2 glacier altimetry acquisitions')
 elif number==717:catalogue_page(['MODIS snow MOD10A1'],'Global and Himalayan snow-cover acquisitions')
 elif number==718:velocity_page()
 elif number==719:outline_page()
 elif number==720:elevation_page()
 elif number==721:status_page()
 else:raise ValueError('Unknown page')

"""CPU-based research dashboard; no WebGL, credentials, or network calls at render."""
import json
from datetime import date
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from . import optical,lakes,altimetry,ARCH,LATEST,GE
from rasterio.warp import transform_bounds
TITLES=['Sentinel-2 Snow and Ice Boundary Candidates','Landsat Historical Snow and Ice Comparison','Normalized Difference Snow Index','Snowline Elevation Proxy','Above and Below Snowline Partition','Glacier Surface Velocity Mask','ICESat-2 ATL06 Elevation Profiles','Repeat-track Elevation Change','High Mountain Asia Glacial Lake Inventory','Glacial Lake Area Change','Glacial Lake Research Screening','Glacier Observation Publication Status']
@st.cache_data(show_spinner=False)
def image(sensor):return optical.load(sensor)
@st.cache_data(show_spinner=False)
def mask(m,window):return optical.refmask(m,window)
@st.cache_data(show_spinner=False)
def elevation():return optical.dem()
@st.cache_data(show_spinner=False)
def lake_data():return lakes.load()
@st.cache_data(show_spinner=False)
def velocities(stride,error):return optical.velocity_mask(stride,error)
def map_image(z,m,label,cmap='viridis',low=None,high=None,outline=None):
 fig,ax=plt.subplots(figsize=(8,6));w,s,e,n=m['bounds'];im=ax.imshow(z,extent=[w,e,s,n],cmap=cmap,vmin=low,vmax=high,interpolation='nearest')
 if outline is not None and outline.any() and not outline.all():ax.contour(outline,levels=[.5],extent=[w,e,s,n],origin='upper',colors=['#ed852e'],linewidths=.6)
 ax.set_xlabel('Easting (m)');ax.set_ylabel('Northing (m)');ax.set_title(label);fig.colorbar(im,ax=ax,shrink=.8);st.pyplot(fig);plt.close(fig)
def lake_map(x,lon,lat):
 fig,ax=plt.subplots(figsize=(9,4));ax.scatter(x[lon],x[lat],s=3,c='#287dbe',alpha=.65);ax.set_xlabel('Longitude (°E)');ax.set_ylabel('Latitude (°N)');ax.grid(alpha=.2);st.pyplot(fig);plt.close(fig)
def download(name):
 p=GE/name
 if p.is_file():st.download_button('Download '+name,p.read_bytes(),file_name=name)
def optical_page(i):
 sensor='landsat' if i==1 else 'sentinel'
 if i==2 and (ARCH/'landsat_pair.npz').exists():sensor=st.selectbox('Satellite',['sentinel','landsat'])
 if not (ARCH/(sensor+'_pair.npz')).exists():
  st.warning('Landsat data acquisition did not complete; no invented comparison is shown. Run the acquisition script with confirmed source scene metadata.');return
 a,m=image(sensor);dates=[x['datetime'][:10] for x in m['scenes']]
 st.caption(f"{sensor} L2 surface reflectance • {dates[0]} / {dates[1]} • {m['pixel_m']} m common grid • EPSG:32644 • Uttarakhand study window (not all Himalaya)")
 st.caption('Source scene cloud percentage is not local coverage. Quality masks reject cloud, shadow, water, saturation and suspect reflectance. Seasonal differences and debris can change NDSI without glacier retreat.')
 t=st.slider('NDSI cutoff',0.,1.,.4,.05)
 r=[optical.classify(a,m,k,t) for k in (0,1)];reference=mask(m,'optical')
 use_reference=st.checkbox('Restrict to historical RGI 6.2 outlines',value=bool(reference.any()),disabled=not bool(reference.any()))
 if not reference.any():st.warning('No reference outline intersects this study grid in the bundled subset. Window-wide snow candidates are not glacier-specific.')
 dom=reference if use_reference else np.ones(reference.shape,bool)
 if i in (0,1):
  metrics=optical.compare(*r,dom,m['pixel_m']);st.write(metrics)
  if metrics['valid_fraction'] is not None and metrics['valid_fraction']<.5:st.warning('Less than half the selected reference area is valid on both dates. Do not extrapolate candidate-area change to the full glacier.')
  for k in (0,1):map_image(np.where(r[k]['valid']&dom,r[k]['snow'].astype(float),np.nan),m,dates[k]+' • snow/ice candidate (1=yes)','Blues',0,1,reference)
  st.caption('Common-valid area change is not a glacier boundary displacement or true retreat rate.')
  download(sensor+'_snow_candidates.kmz')
 else:
  k=st.selectbox('Observation date',range(2),format_func=lambda k:dates[k],index=1)
  if i==2:
   map_image(np.where(dom,r[k]['ndsi'],np.nan),m,'NDSI (green − SWIR) / (green + SWIR)','RdBu',-1,1,reference);download('sentinel_ndsi.kmz')
  else:
   dem,meta=elevation();step=st.select_slider('Elevation bin (m)',[50,100,150,200,300],100)
   bins,proxy=optical.snowline(r[k],dem,dom,step)
   st.dataframe(bins,hide_index=True);st.line_chart(bins.set_index('low_m')['snow_fraction'])
   st.metric('Single 50% upward snow-fraction crossing',f'{proxy:.0f} m' if proxy is not None else 'Not resolved')
   st.caption('A crossing may be influenced by sparse and uneven coverage, terrain shadow, and scene date. Copernicus DSM (EGM2008). Candidate snowline proxy only, not a measured equilibrium line or mass balance.')
   if i==4 and proxy is not None:
    valid=dom&r[k]['valid']&np.isfinite(dem);above=valid&(dem>=proxy);below=valid&~above;area=m['pixel_m']**2/1e6
    st.write({'above_proxy_km2':float(above.sum()*area),'below_proxy_km2':float(below.sum()*area)})
    map_image(np.where(valid,above.astype(float),np.nan),m,'Above (1) / below (0) snowline proxy','coolwarm',0,1,reference)
 with st.expander('Scientific provenance'):st.json(m)
def velocity_page():
 st.caption('ITS_LIVE image-pair annualized surface speed; measured-only pixels below chosen uncertainty, intersected with older RGI polygons. No current glacier boundary claim.')
 error=st.slider('Maximum reported velocity uncertainty (m/year)',25,500,200,25);stride=st.select_slider('Sampling stride (native pixels)',[1,2,4,8],4)
 d,ref,valid,meta=velocities(stride,error);x,y=d['x'],d['y'];dx=np.median(np.diff(x));dy=-np.median(np.diff(y));m={'bounds':[x[0]-dx/2,y[-1]-dy/2,x[-1]+dx/2,y[0]+dy/2]}
 st.write({'image_pair':f"{d['date1']} — {d['date2']}",'valid_in_reference':int(valid.sum()),'valid_outside_reference':int((d['valid']&~ref).sum()),'median_sampled_m_per_year':float(np.median(d['speed'][valid])) if valid.any() else None})
 map_image(np.where(valid,d['speed'],np.nan),m,'Reference-glacier-masked sample (m/year)','magma',0,500,ref);download('itslive_rgi_masked.kmz')
 st.json(meta)
def alt_page(i):
 st.info('Actual ATL06 granules have not been bundled: the public OpenAltimetry track request returned an application error. Download authentic granules from NASA Earthdata Search and upload locally (≤50 MB each). No synthetic result is displayed as an observation.')
 st.link_button('NASA Earthdata Search','https://search.earthdata.nasa.gov/')
 st.caption('ATL06 heights are WGS84 ellipsoid heights, not the Copernicus orthometric DEM. This is not ice thickness or subsurface measurement.')
 sigma=st.slider('Maximum segment height uncertainty (m)',.1,10.,2.,.1)
 a=st.file_uploader('First ATL06 HDF5 granule',type=['h5','hdf5'],key='first')
 if i==7:b=st.file_uploader('Repeat ATL06 HDF5 granule',type=['h5','hdf5'],key='last')
 if not a:return
 try:
  x=altimetry.read(a.getvalue(),sigma);st.write(f'{len(x):,} quality-screened segments');st.dataframe(x.head(200),hide_index=True)
  if i==6:
   st.scatter_chart(x,x='latitude',y='h_li',color='beam');st.download_button('Export segment CSV',x.to_csv(index=False),'atl06_segments.csv');return
  if not b:return
  y=altimetry.read(b.getvalue(),sigma);rga=altimetry.track_id(a.name);rgb=altimetry.track_id(b.name)
  st.write('Reference ground tracks:',rga,rgb)
  first=st.date_input('First acquisition date',date(2020,1,1));last=st.date_input('Repeat acquisition date',date(2025,1,1))
  distance=st.slider('Maximum approximate great-circle separation (m)',1,100,30)
  z=altimetry.compare(x,y,rga,rgb,first,last,distance);st.write({'matched_segments':len(z),'median_dh_m':float(z.dh_m.median()) if len(z) else None})
  st.dataframe(z.head(200),hide_index=True);st.download_button('Export matched changes',z.to_csv(index=False),'atl06_dh.csv')
  st.warning('Same RGT, beam and segment ID are screening criteria only. Terrain slope, geolocation, seasonal snow and systematic corrections have not been solved.')
 except (ValueError,OSError,KeyError,TypeError) as exc:st.error(str(exc))
def lake_page(i):
 d,m=lake_data();st.caption('Hi-MAG v3.0, Chen et al. 2021 • 2008–2017 annual inventory • CC BY 4.0 • historical, not live lake geometry.')
 region=st.selectbox('HMA subregion',['All']+sorted(d.subregion.dropna().unique().tolist()))
 if i==8:
  year=st.slider('Inventory year',2008,2017,2017);area=st.number_input('Minimum source area (m²)',0,10000000,0,1000);x=lakes.select(d,year,region,area)
  st.metric('Selected valid-geometry historical records',len(x));lake_map(x,'lon','lat') if len(x) else None
  st.dataframe(x.drop(columns=['x','y']).head(500),hide_index=True);st.caption('Table preview: first 500; download contains all selected valid-geometry rows. Full source-row archive (including flagged invalid geometry) is in the source package. Centroids, not polygons.')
  st.download_button('Download selected inventory CSV',x.to_csv(index=False),'himag_selection.csv');download('himag_2017_centroids.kmz')
 else:
  first=st.slider('First inventory year',2008,2016,2008);last=st.slider('Final inventory year',first+1,2017,2017);dist=st.slider('Maximum centroid separation (m)',25,1000,300,25)
  x=lakes.matches(d,first,last,region,dist)
  st.caption('Only unique IDs in both selected years, same subregion, nearby projected centroids. Candidate matches require imagery review; changed ID, newly formed and disappeared lakes are not represented.')
  if i==10:
   area=st.number_input('Minimum final area (m²)',0,10000000,100000,10000)
   change=st.number_input('Minimum increase (m²)',0,10000000,20000,1000)
   pct=st.number_input('Minimum increase (%)',0.,1000.,20.,5.)
   x=lakes.review(x,area,change,pct)
   st.warning('Research shortlist only. NOT an outburst probability, flood warning, downstream inundation map or risk classification. Lake dam material, freeboard, slope instability and current imagery require independent expert assessment.')
  st.metric('Candidate matched records',len(x));cols=['lake_id','subregion_last','area_m2_first','area_m2_last','area_change_m2','change_pct','centroid_shift_m','lon_last','lat_last']
  if len(x):lake_map(x,'lon_last','lat_last')
  st.dataframe(x[cols].head(500),hide_index=True);st.download_button('Export candidate matches CSV',x[cols].to_csv(index=False),'himag_candidates.csv');download('himag_growth_review.kmz')
 with st.expander('Dataset attribution and source'):st.json(m)
def status_page():
 from .publication import status
 st.caption('Daily metadata status does not imply daily pixel observations. New image analyses require source acquisition and review.')
 p=LATEST/'status.json';s=json.loads(p.read_text()) if p.exists() else status()
 st.json(s);download('live_catalogue.kml')
 with st.expander('Update configuration'):st.code('python scripts/update_glacier_v10b.py\n.github/workflows/update_glacier_v10b.yml')
def page(num):
 i=num-722;st.title(TITLES[i]);st.caption('GLACIER-LIVE-V1.0B | dated Earth-observation research')
 try:
  if i<=4:optical_page(i)
  elif i==5:velocity_page()
  elif i in (6,7):alt_page(i)
  elif i<=10:lake_page(i)
  else:status_page()
 except (OSError,ValueError,KeyError,ImportError) as exc:st.error(f'Data or dependency unavailable: {exc}')

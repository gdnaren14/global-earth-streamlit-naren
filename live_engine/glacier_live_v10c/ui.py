"""Streamlit pages 734–745; CPU plots avoid WebGL dependency."""
import json
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from rasterio.transform import from_bounds,xy
from . import imagery,terrain,providers,hydrology,GE,LATEST
TITLES=['Himalayan Glacial Lake Satellite Monitoring','Sentinel-1 SAR Lake Mapping','Sentinel-2 Lake Boundary Candidates','Glacial Lake Water-Level Analysis','Lake Storage Volume Scenarios','Moraine-Dammed Lake Evidence Review','Hypothetical GLOF Hydrograph','Local Downstream Terrain and Catchment','Himalayan Snowmelt Runoff Model','Glacier-Fed River Discharge Monitoring','Hydrological Scenario Sensitivity','Integrated Himalayan Cryosphere Digital Twin']
@st.cache_data(show_spinner=False)
def img(kind):return imagery.load(kind)
@st.cache_data(show_spinner=False)
def topo():return terrain.default()
def download(name):
 p=GE/name
 if p.exists():st.download_button('Download '+name,p.read_bytes(),name)
def image_plot(r,m,label,cmap,vmin,vmax,water=True):
 fig,ax=plt.subplots(figsize=(8,5));w,s,e,n=m['bounds'];im=ax.imshow(r['index'],extent=[w,e,s,n],cmap=cmap,vmin=vmin,vmax=vmax,interpolation='nearest')
 ref=r['reference'];ax.contour(ref,levels=[.5],extent=[w,e,s,n],origin='upper',colors=['#e57d18'],linewidths=1)
 if water and r['water'].any():ax.contour(r['water'],levels=[.5],extent=[w,e,s,n],origin='upper',colors=['#00dfff'],linewidths=.9)
 ax.set_xlabel('Easting (m), UTM 45N');ax.set_ylabel('Northing (m)');ax.set_title(label);fig.colorbar(im,ax=ax,shrink=.8)
 st.pyplot(fig);plt.close(fig)
def optical_table():
 a,m=img('optical');rows=[]
 for i,s in enumerate(m['scenes']):
  r=imagery.optical(a,m,i);v=imagery.stats(r,m)
  rows.append({'date':s['datetime'][:10],'scene':s['id'],'reference_valid_fraction':v['reference_valid_fraction'],'search_valid_fraction':v['search_valid_fraction'],'candidate_area_m2':v['candidate_area_m2'] if v['reference_valid_fraction']>=.7 and v['search_valid_fraction']>=.5 else None,'partial_candidate_pixels':v['candidate_pixels']})
 return pd.DataFrame(rows)
def catalogue():
 rows=providers.catalogue_rows();st.caption('Newest bounded scene catalogue metadata (not new pixel classification).')
 if rows:st.dataframe(pd.DataFrame([{k:v for k,v in r.items() if k!='geometry'} for r in rows]),hide_index=True)
 else:st.info('No catalogue response available.')
 download('live_catalogue.kml')
def optical_page():
 a,m=img('optical');st.caption('Actual Sentinel-2 L2A data near Imja Tsho, Nepal; 20 m UTM grid. Orange: 2017 Hi-MAG source outline; cyan: unreviewed water candidates. Sensor acquisition date is not retrieval date.')
 k=st.selectbox('Acquisition',range(len(m['scenes'])),format_func=lambda j:m['scenes'][j]['datetime'][:10],index=len(m['scenes'])-1)
 cutoff=st.slider('MNDWI cutoff',-.2,.6,.15,.05);r=imagery.optical(a,m,k,cutoff);v=imagery.stats(r,m)
 st.write({'valid_reference_fraction':v['reference_valid_fraction'],'valid_search_fraction':v['search_valid_fraction'],'candidate_pixels':v['candidate_pixels']})
 if v['reference_valid_fraction']>=.7 and v['search_valid_fraction']>=.5:st.metric('Screened candidate area (m²)',f"{v['candidate_area_m2']:,}")
 else:st.warning('Insufficient valid coverage for an area estimate. The colored pixels are partial candidates only.')
 image_plot(r,m,'MNDWI; cloud, ice and terrain shadow removed','RdBu',-1,1)
 st.caption('MNDWI=(green−SWIR)/(green+SWIR), NDWI=(green−NIR)/(green+NIR). Earth Search already-applied BOA offset flag honored. SCL classes 4/5/6 only. Search within 500 m historic shoreline buffer; connected patches touching the reference retained. Mixed pixels, frozen water and mountain shadow are unresolved.')
 st.dataframe(optical_table(),hide_index=True)
 if len(m['scenes'])>1:
  r0=imagery.optical(a,m,0,cutoff);d=imagery.difference(r0,r,m['pixel_m'])
  st.write({'common_valid_search_fraction':d['common_valid_fraction']})
  if d['common_valid_fraction']>=.7 and k>0:st.write({'common_valid_candidate_area_change_m2':d['delta_common_m2']})
  else:st.info('Area-change estimate withheld: common valid search coverage <70% or same date.')
 geo=imagery.polygons(r,m,m['scenes'][k]['datetime']);st.download_button('Download partial candidate GeoJSON',json.dumps(geo),'lake_candidates.geojson',mime='application/geo+json');download('sentinel2_water_candidates.kmz')
 with st.expander('Scene provenance'):st.json(m['scenes'][k])
def sar_page():
 a,m=img('sar');st.caption('Actual Sentinel-1 RTC gamma-nought linear-power observations; converted to dB. Dark backscatter can be water, shadow, smooth ice, or other materials. Terrain correction does not remove all layover/shadow.')
 k=st.selectbox('SAR acquisition',range(len(m['scenes'])),format_func=lambda j:m['scenes'][j]['datetime'][:10])
 vv=st.slider('VV screening threshold (dB)',-30,-5,-17);vh=st.slider('VH screening threshold (dB)',-35,-10,-24)
 r=imagery.sar(a,m,k,vv,vh);v=imagery.stats(r,m);st.write({'dark_candidate_pixels':v['candidate_pixels'],'dark_candidate_area_m2_not_lake_area':v['candidate_area_m2'],'valid_numeric_fraction':v['search_valid_fraction']})
 image_plot(r,m,'VV gamma-nought (dB); cyan = dark patches','gray',-25,0)
 st.warning('The candidate area is NOT a lake extent measurement; no terrain-visibility mask or independent confirmation is included.')
 download('sentinel1_dark_candidates.kmz')
 with st.expander('Source provenance'):st.json(m['scenes'][k])
def stage_page():
 st.info('No measured lake-stage series is bundled. Copernicus DSM elevation and optical water area are not lake-level observations. Upload same-datum gauge or independently verified satellite altimetry data.')
 st.download_button('Download CSV header',b'date,level_m,datum,source\n','lake_stage_template.csv')
 a=st.file_uploader('Lake level CSV (≤2 MB)',type='csv')
 if a:
  d=hydrology.stage_csv(a.getvalue());st.write({'datum':str(d.datum.iloc[0]),'observations':len(d),'net_change_m':float(d.change_from_first_m.iloc[-1])});st.line_chart(d.set_index('date')['level_m']);st.dataframe(d,hide_index=True)
def volume_page():
 st.warning('Illustrative geometric storage brackets only. Do not substitute these for lake bathymetry, reservoir volume, or available outburst volume.')
 area=st.number_input('Assumed surface area (km²)',.01,100.,1.,.05)
 a=st.number_input('Assumed lower mean depth (m)',.1,500.,5.,1.);b=st.number_input('Assumed upper mean depth (m)',.1,500.,25.,1.)
 lo,hi=hydrology.volume_bracket(area*1e6,a,b);st.metric('Hypothetical storage bracket',f'{lo/1e6:.3f}–{hi/1e6:.3f} million m³');st.latex('V=A\\bar{d}')
 st.caption('Not parameterized to Imja Tsho or any actual dam. No empirical area-volume law is assumed.')
def review_page():
 st.warning('Evidence checklist, not a risk rating or automated moraine dam diagnosis. No stability conclusion follows from these items.')
 items=['Current cloud-free lake extent reviewed','Independent bathymetry or water level reviewed','Dam material and condition field survey reviewed','Outlet and freeboard field survey reviewed','Upstream slope and ice conditions reviewed','Hydraulic and downstream exposure model independently validated','Official monitoring and emergency protocols reviewed']
 status={x:st.selectbox(x,['Not assessed','Evidence provided; review pending','Expert reviewed'],key=f'evidence{i}') for i,x in enumerate(items)}
 notes=st.text_area('Sources, dates and limitations')
 st.download_button('Export evidence review',json.dumps({'review':status,'notes':notes,'warning':'Not a danger score or safety decision'},indent=2),'lake_evidence_review.json')
def hydrograph_page():
 st.warning('Generic, unlocated triangular discharge pulse for education. Not connected to Imja Tsho or any actual dam, downstream routing or inundation forecast.')
 v=st.number_input('Hypothetical released water (m³)',1000.,100000000.,1000000.,10000.)
 t=st.slider('Hypothetical duration (hours)',1.,72.,12.,1.);r=st.slider('Peak time fraction',.1,.9,.35,.05)
 x=hydrology.abstract_hydrograph(v,t,r);st.line_chart(x.set_index('hours'));st.metric('Illustrative peak (m³/s)',f"{x.scenario_discharge_m3_s.max():.2f}")
 volume=np.trapezoid(x.scenario_discharge_m3_s,x.hours*3600);st.write({'integrated_volume_m3':float(volume),'assumed_volume_m3':v});st.download_button('Download scenario CSV',x.to_csv(index=False),'hypothetical_hydrograph.csv')
def terrain_page():
 a,m,d,cell,_,_=topo();h,w=m['shape'];r,c=cell
 st.caption('Actual Copernicus GLO-30 DSM reprojected to 90 m. Priority-flood filling plus acyclic D8 routing. Generic computational outlet, not verified river gauge or lake outlet.')
 lon,lat=terrain.coords(m,[cell])[0]
 x=st.number_input('Outlet longitude (°E)',86.832,86.988,float(lon),.001,format='%.5f');y=st.number_input('Outlet latitude (°N)',27.802,27.948,float(lat),.001,format='%.5f')
 r,c=terrain.nearest_outlet(d,m,x,y,window=2);mask,edge=terrain.catchment(d,r,c);path=terrain.downstream(d,r,c)
 actual=terrain.coords(m,[(r,c)])[0];st.write({'snapped_longitude':actual[0],'snapped_latitude':actual[1],'local_upstream_area_km2':float(mask.sum()*m['pixel_m']**2/1e6),'reaches_edge_margin':edge})
 w0,s,e,n=m['bounds'];t=from_bounds(*m['bounds'],w,h);fig,ax=plt.subplots(figsize=(8,6));im=ax.imshow(a['elevation'],extent=[w0,e,s,n],cmap='terrain');ax.contour(mask,levels=[.5],extent=[w0,e,s,n],origin='upper',colors=['#2cdaff'],linewidths=1.1)
 rr,cc=zip(*path);xp,yp=xy(t,rr,cc);ax.plot(xp,yp,'k-',lw=1.5,label='Local topographic receiver');ax.scatter(xp[0],yp[0],c='red',s=35,label='Snapped outlet');ax.legend();fig.colorbar(im,ax=ax,label='DSM elevation (m, EGM2008)');ax.set_xlabel('Easting (m)');ax.set_ylabel('Northing (m)');st.pyplot(fig);plt.close(fig)
 st.warning('A cropped DSM cannot establish the full river basin, and the receiver line is NOT a flood path. No hydraulic routing, terrain corrections for channels, bridges or lake dams.')
 download('local_terrain_catchment.kmz')
def forcing():
 mode=st.radio('Model forcing',['June–August 2025 archive','Latest past/forecast model series'],horizontal=True)
 kind='summer' if mode.startswith('June') else 'weather';r,loc=providers.read(kind);d=providers.daily(r['payload'])
 st.caption(f"Open-Meteo {kind} model grid; {loc}; retrieved {r['retrieved_utc']}. Point forcing, not measured mountain station data. Past and forecast data may be stitched; no issue-time split inferred.")
 st.write({'model_grid_lat':r['payload']['latitude'],'model_grid_lon':r['payload']['longitude'],'provider_elevation_m':r['payload'].get('elevation')})
 if d[['temperature_2m_mean','precipitation_sum']].isna().any().any():raise ValueError('Missing daily forcing: no gap filling')
 return d
def runoff_page(i):
 d=forcing();st.warning('Illustrative degree-day snow bucket. Initial SWE, snow area, melt factor and runoff coefficient are user assumptions, not calibrated basin conditions. No glacier-ice melt, routing, rain-on-snow energy or flood forecasting.')
 area=st.number_input('Illustrative catchment area (km²)',.1,1000.,10.,1.);swe=st.slider('Initial assumed SWE (mm)',0,1500,150,10);ddf=st.slider('Degree-day factor (mm SWE / °C / day)',0.,10.,3.,.5);rc=st.slider('Runoff fraction',0.,1.,.65,.05)
 temp=d.temperature_2m_mean.to_numpy();p=d.precipitation_sum.to_numpy()
 if i==8:
  x=hydrology.snowmelt(temp,p,swe,ddf,area,rc);x.index=d.index;st.line_chart(x[['swe_end_mm','melt_mm','runoff_mm']]);st.write({'illustrative_melt_mm':float(x.melt_mm.sum()),'illustrative_runoff_m3':float(x.runoff_m3_day.sum()),'max_daily_balance_residual_mm':float(x.balance_error_mm.abs().max())});st.download_button('Export scenario CSV',x.to_csv(),'snowmelt_scenario.csv')
 else:
  x=hydrology.scenarios(temp,p,swe,ddf,area,rc);st.dataframe(x,hide_index=True);st.line_chart(x.pivot(index='temperature_offset_c',columns='precipitation_factor',values='runoff_m3'));st.caption('Temperature and precipitation perturbations applied independently. Not climate projections or probability estimates.')
def river_page():
 r,loc=providers.read('river');i=st.selectbox('Regional sample grid',range(len(providers.POINTS)),format_func=lambda j:providers.POINTS[j][0]);label,lat,lon=providers.POINTS[i];d=r['payload'][i];x=providers.daily(d)
 st.caption(f"Open-Meteo GloFAS provider-default model selection; {loc}; retrieved {r['retrieved_utc']}. Model discharge, not gauge measurements. Nearby river snapping can select a different river; named catchment association is unverified.")
 st.write({'requested_lat_lon':[lat,lon],'returned_grid_lat_lon':[d['latitude'],d['longitude']],'units':'m³/s','first_date':str(x.index[0].date()),'last_date':str(x.index[-1].date())})
 st.line_chart(x['river_discharge']);st.dataframe(x);st.download_button('Export modeled discharge CSV',x.to_csv(),'modeled_discharge.csv');download('modeled_river_grids.kml')
def status():
 st.caption('Measured/bundled imagery, provider model series, metadata and hypothetical scenarios are separate products; not an emergency warning system.')
 table=optical_table();st.subheader('Dated Sentinel-2 lake candidates');st.dataframe(table,hide_index=True)
 sa,sm=img('sar');st.subheader('SAR observations — dark pixels are not confirmed water')
 st.dataframe(pd.DataFrame([{'date':scene['datetime'][:10],'dark_candidate_pixels':imagery.stats(imagery.sar(sa,sm,i),sm)['candidate_pixels']} for i,scene in enumerate(sm['scenes'])]),hide_index=True)
 _,dm,_,_,mask,edge=topo();st.write({'local_terrain_cells_km2':float(mask.sum()*dm['pixel_m']**2/1e6),'possible_crop_clipping':edge})
 st.subheader('Modeled regional river-discharge samples')
 try:
  rec,loc=providers.read('river');series=pd.concat([providers.daily(q)['river_discharge'].rename(p[0]) for p,q in zip(providers.POINTS,rec['payload'])],axis=1);st.line_chart(series)
  st.caption(f'GloFAS modeled values (m³/s); {loc}; retrieved {rec["retrieved_utc"]}; gauge identity not verified.')
 except FileNotFoundError:st.info('River series unavailable.')
 st.subheader('Refresh provenance')
 p=LATEST/'refresh_status.json'
 if p.exists():st.json(json.loads(p.read_text()))
 else:st.info('No workflow status has been published.')
 catalogue()
def monitor():
 st.caption('Study window: Imja Tsho reference polygon in Nepal, and acquisition metadata. Global/HMA inventory remains in earlier pages 710–733.')
 st.write(imagery.reference()['properties']);st.dataframe(optical_table(),hide_index=True);catalogue()
def page(num):
 i=num-734;st.title(TITLES[i]);st.caption('GLACIER-LIVE-V1.0C | research and educational visualization')
 try:
  if i==0:monitor()
  elif i==1:sar_page()
  elif i==2:optical_page()
  elif i==3:stage_page()
  elif i==4:volume_page()
  elif i==5:review_page()
  elif i==6:hydrograph_page()
  elif i==7:terrain_page()
  elif i==8:runoff_page(i)
  elif i==9:river_page()
  elif i==10:runoff_page(i)
  else:status()
 except (ValueError,KeyError,OSError,TypeError) as exc:st.error(f'Data or input unavailable: {exc}')

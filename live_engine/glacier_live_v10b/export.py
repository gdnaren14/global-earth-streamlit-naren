"""Google Earth exports with WGS84 reprojection and explicit source dates."""
import io,json
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
from PIL import Image
from matplotlib import colormaps
from rasterio.warp import transform_bounds,reproject,Resampling
from rasterio.transform import from_bounds
from shapely.geometry import shape
from live_engine.glacier_live_v10a import kml
from . import optical,lakes,GE
def overlays(layers,m,title):
 # Reproject actual values AND validity using nearest-neighbour so no interpolation across masks.
 h,w=m['shape'];bounds=transform_bounds(m['crs'],'EPSG:4326',*m['bounds'],densify_pts=21)
 dst=from_bounds(*bounds,w,h);src=from_bounds(*m['bounds'],w,h)
 r,d=kml.doc(title,'Dated, quality-screened research imagery, not a current glacier boundary. Transparent means invalid or outside source window.')
 b=io.BytesIO()
 with ZipFile(b,'w',ZIP_DEFLATED) as z:
  for i,(name,a,cmap,vmin,vmax) in enumerate(layers):
   arr=np.full((h,w),np.nan,np.float32)
   reproject(a.astype(np.float32),arr,src_transform=src,src_crs=m['crs'],src_nodata=np.nan,dst_transform=dst,dst_crs='EPSG:4326',dst_nodata=np.nan,resampling=Resampling.nearest)
   valid=np.isfinite(arr);scaled=np.clip((np.nan_to_num(arr,nan=vmin)-vmin)/(vmax-vmin),0,1)
   rgba=colormaps[cmap](scaled,bytes=True);rgba[:,:,3]=np.where(valid,220,0).astype(np.uint8)
   img=io.BytesIO();Image.fromarray(rgba,'RGBA').save(img,format='PNG');p=f'overlay_{i}.png';z.writestr(p,img.getvalue())
   o=kml.node(d,'GroundOverlay');kml.node(o,'name',name);kml.node(o,'visibility',int(i==len(layers)-1));kml.node(kml.node(o,'Icon'),'href',p)
   box=kml.node(o,'LatLonBox')
   for key,v in zip(('west','south','east','north'),bounds):kml.node(box,key,v)
  z.writestr('doc.kml',kml.result(r))
 return b.getvalue()
def export_all():
 GE.mkdir(parents=True,exist_ok=True);links=[]
 def save(name,data,label):
  (GE/name).write_bytes(data);links.append((label,name))
 for sensor in ('sentinel','landsat'):
  try:a,m=optical.load(sensor)
  except FileNotFoundError:continue
  rr=[optical.classify(a,m,i) for i in (0,1)];ref=optical.refmask(m,'optical')
  dates=[s['datetime'][:10] for s in m['scenes']]
  layers=[(dates[i]+' candidate; blue=yes, pale=no',np.where(r['valid'],r['snow'].astype(float),np.nan),'Blues',0,1) for i,r in enumerate(rr)]
  save(sensor+'_snow_candidates.kmz',overlays(layers,m,sensor+' snow/ice candidates'),sensor+' snow/ice candidates')
  if sensor=='sentinel':
   layers=[(dates[i]+' NDSI [-1,1]',r['ndsi'],'RdBu',-1,1) for i,r in enumerate(rr)]
   save('sentinel_ndsi.kmz',overlays(layers,m,'Sentinel-2 NDSI'), 'Sentinel-2 NDSI')
 r,d=kml.doc('RGI 6.2 historical reference outline subset','Reference polygons only, not current glacier extents.')
 style=kml.node(d,'Style',id='reference');kml.node(kml.node(style,'LineStyle'),'color','ff00aaff');kml.node(kml.node(style,'PolyStyle'),'fill',0)
 for window in ('optical','velocity'):
  f=kml.node(d,'Folder');kml.node(f,'name',window)
  for item in optical.outlines(window):
   p=kml.placemark(f,item['properties']['id'],json.dumps(item['properties']));kml.node(p,'styleUrl','#reference');kml.geom(p,shape(item['geometry']))
 save('rgi62_reference_outlines.kmz',kml.kmz(kml.result(r)),'Historical reference polygons')
 v,ref,valid,meta=optical.velocity_mask();v['valid']=valid
 from live_engine.glacier_live_v10a import velocity
 pts=velocity.points(v);r,d=kml.doc('ITS_LIVE reference-glacier-masked surface motion',f"{v['date1']} / {v['date2']}; sampled, annualized m/year; RGI 6.2 historical outline mask")
 kml.style_points(d,{'sample':'ff44ccff'})
 for item in pts:
  p=kml.placemark(d,f"{item['speed_m_per_year']:.1f} m/year",f"Uncertainty: {item['error_m_per_year']:.1f} m/year");kml.node(p,'styleUrl','#sample');kml.pt(p,item['lon'],item['lat'])
 save('itslive_rgi_masked.kmz',kml.kmz(kml.result(r)),'ITS_LIVE masked surface motion')
 data,meta=lakes.load()
 for name,x,review in [('himag_2017_centroids.kmz',lakes.select(data,2017),False),('himag_growth_review.kmz',lakes.review(lakes.matches(data)),True)]:
  r,d=kml.doc('Hi-MAG lake candidate growth review, 2008–2017' if review else 'Hi-MAG 2017 inventory centroids','Chen et al., CC BY 4.0; doi:10.5281/zenodo.4275164. Historical records; not present-day outburst hazards.')
  kml.style_points(d,{'lake':'ffdfb450'})
  for item in x.itertuples():
   desc=f"Area: {item.area_m2_last:.1f} m²; change: {item.area_change_m2:.1f} m² / {item.change_pct:.1f}%; candidate match only" if review else f"Area: {item.area_m2:.1f} m²; type: {item.type}; {item.subregion}; 2017"
   p=kml.placemark(d,item.lake_id,desc);kml.node(p,'styleUrl','#lake');kml.pt(p,item.lon_last if review else item.lon,item.lat_last if review else item.lat)
  save(name,kml.kmz(kml.result(r)), 'Hi-MAG candidate area increase' if review else '2017 Hi-MAG inventory')
 links.append(('Latest catalogue metadata','live_catalogue.kml'));(GE/'doc.kml').write_bytes(kml.network(links))
 r,d=kml.doc('Glacier catalogue automatic network link','Requires the public repository and committed workflow outputs; metadata only.')
 p=kml.node(d,'NetworkLink');kml.node(p,'name','Latest glacier catalogue');l=kml.node(p,'Link');kml.node(l,'href','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/glacier_live_v10b/live_catalogue.kml');kml.node(l,'refreshMode','onInterval');kml.node(l,'refreshInterval',3600);(GE/'glacier_v10b_network.kml').write_bytes(kml.result(r))
 return links

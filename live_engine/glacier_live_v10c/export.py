"""Date-labeled, WGS84 Google Earth products; no GLOF forecast map."""
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
import json,os,tempfile
import numpy as np
from PIL import Image
from matplotlib import colormaps
from shapely.geometry import shape
from rasterio.transform import from_bounds
from rasterio.warp import transform_bounds,reproject,Resampling
from live_engine.glacier_live_v10a import kml
from . import imagery,terrain,providers,GE

def atomic_bytes(path,data):
 path.parent.mkdir(exist_ok=True,parents=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:tmp=f.name;f.write(data)
 try:os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)

def overlays(layers,m,title,desc):
 r,d=kml.doc(title,desc);h,w=m['shape'];bounds=transform_bounds(m['crs'],'EPSG:4326',*m['bounds'],densify_pts=21);dst=from_bounds(*bounds,w,h);src=from_bounds(*m['bounds'],w,h);b=BytesIO()
 with ZipFile(b,'w',ZIP_DEFLATED) as z:
  for i,(name,a,cmap,vmin,vmax) in enumerate(layers):
   arr=np.full((h,w),np.nan,np.float32);reproject(a.astype(np.float32),arr,src_transform=src,src_crs=m['crs'],src_nodata=np.nan,dst_transform=dst,dst_crs='EPSG:4326',dst_nodata=np.nan,resampling=Resampling.nearest)
   valid=np.isfinite(arr);scaled=np.clip((np.nan_to_num(arr,nan=vmin)-vmin)/(vmax-vmin),0,1);rgba=colormaps[cmap](scaled,bytes=True);rgba[:,:,3]=np.where(valid,210,0).astype(np.uint8);buf=BytesIO();Image.fromarray(rgba).save(buf,format='PNG');p=f'overlay_{i}.png';z.writestr(p,buf.getvalue())
   o=kml.node(d,'GroundOverlay');kml.node(o,'name',name);kml.node(o,'visibility',int(i==len(layers)-1));kml.node(kml.node(o,'Icon'),'href',p);box=kml.node(o,'LatLonBox')
   for key,v in zip(('west','south','east','north'),bounds):kml.node(box,key,v)
  z.writestr('doc.kml',kml.result(r))
 return b.getvalue()

def dynamic():
 r,d=kml.doc('Imja region satellite catalogue','Acquisition metadata only; not new classified imagery.')
 for row in providers.catalogue_rows():
  try:
   g=shape(row['geometry'])
   if g.is_empty or not g.is_valid or g.geom_type not in ('Polygon','MultiPolygon') or any(not np.isfinite(x) for x in g.bounds) or g.bounds[0]<-180 or g.bounds[2]>180 or g.bounds[1]<-90 or g.bounds[3]>90:continue
   p=kml.placemark(d,row['sensor']+' '+row['id'],f"Acquisition: {row['date']} / retrieved {row['retrieved']}");kml.geom(p,g)
  except (ValueError,TypeError,AttributeError):continue
 atomic_bytes(GE/'live_catalogue.kml',kml.result(r))
 r,d=kml.doc('Regional GloFAS modeled grid discharge','Modeled point samples; not gauges, not verified river identity; no disaster warning.')
 try:
  rec,loc=providers.read('river')
  for data,(label,lat,lon) in zip(rec['payload'],providers.POINTS):
   v=providers.daily(data);desc=f"Retrieved {rec['retrieved_utc']} / {loc}; request ({lat}, {lon}); grid returned ({data['latitude']}, {data['longitude']}). Daily modeled values m³/s.\n"+v.to_string()
   p=kml.placemark(d,label,desc);kml.pt(p,data['longitude'],data['latitude'])
 except FileNotFoundError:pass
 atomic_bytes(GE/'modeled_river_grids.kml',kml.result(r))
def fixed():
 links=[]
 def save(name,raw,label):atomic_bytes(GE/name,raw);links.append((label,name))
 r,d=kml.doc('Hi-MAG 2017 outline','Historical polygon GL086925E27898N; Chen et al. 2021, CC BY 4.0, doi:10.5281/zenodo.4275164. Not current water extent.')
 f=imagery.reference();kml.geom(kml.placemark(d,'2017 reference',json.dumps(f['properties'])),shape(f['geometry']));save('historical_lake_outline.kml',kml.result(r),'2017 reference shoreline')
 for kind,fun,cmap,lo,hi,name in [('optical',imagery.optical,'RdBu',-1,1,'sentinel2_water_candidates.kmz'),('sar',imagery.sar,'gray',-25,0,'sentinel1_dark_candidates.kmz')]:
  a,m=imagery.load(kind);layers=[]
  for i,s in enumerate(m['scenes']):
   result=fun(a,m,i);date=s['datetime'][:10];layers.append((date+' index / backscatter',result['index'],cmap,lo,hi));layers.append((date+' partial unreviewed candidate pixels',np.where(result['water'],1.,np.nan),'cool',0,1))
  save(name,overlays(layers,m,kind+' study window','Actual source image windows; partial candidates not confirmed water extent. SAR lacks terrain visibility mask. Do not use for safety decisions.'),kind+' actual imagery / candidates')
 a,m,d,cell,mask,edge=terrain.default()
 save('local_terrain_catchment.kmz',overlays([('Copernicus 90m DSM',a['elevation'],'terrain',4000,7500),('Local upstream cells; not official basin',np.where(mask,1.,np.nan),'Blues',0,1)],m,'Local upstream topographic cells','Local clipped DSM, not a flood extent or downstream hydraulic model. Generic computational outlet.'),'Local terrain catchment')
 dynamic();links.extend([('Satellite catalogue metadata','live_catalogue.kml'),('Modeled GloFAS samples','modeled_river_grids.kml')]);atomic_bytes(GE/'doc.kml',kml.network(links))
 r,d=kml.doc('Automatic model and metadata links','Requires the published public GitHub repository. Metadata and model samples, not new satellite image classification.')
 for label,name in links[-2:]:
  p=kml.node(d,'NetworkLink');kml.node(p,'name',label);l=kml.node(p,'Link');kml.node(l,'href','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/glacier_live_v10c/'+name);kml.node(l,'refreshMode','onInterval');kml.node(l,'refreshInterval',3600)
 atomic_bytes(GE/'glacier_v10c_network.kml',kml.result(r));return links

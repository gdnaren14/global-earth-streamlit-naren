"""Build project-local DEM and RGI 6.2 regional polygon subsets from downloaded archives."""
import argparse,json,hashlib,zipfile,io
from pathlib import Path
import numpy as np, shapefile,rasterio
from shapely.geometry import box,shape,mapping
from shapely import make_valid
from rasterio.warp import reproject,Resampling
from rasterio.transform import from_bounds
p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
out=a.output;out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((out/'sentinel_pair.json').read_text());h,w=m['shape'];arr=np.full((h,w),np.nan,np.float32)
with rasterio.open(a.raw/'dem.tif') as src:
 reproject(src.read(1),arr,src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,dst_transform=from_bounds(*m['bounds'],w,h),dst_crs=m['crs'],dst_nodata=np.nan,resampling=Resampling.bilinear)
np.savez_compressed(out/'dem_on_sentinel.npz',elevation=arr)
item=json.loads((a.raw/'dem_item.json').read_text())['item']
(out/'dem_metadata.json').write_text(json.dumps({'dataset':'Copernicus GLO-30 DSM','id':item['id'],'source_url':item['assets']['data']['href'] if 'data' in item['assets'] else 'https://copernicus-dem-30m.s3.amazonaws.com/','vertical_reference':'EGM2008 orthometric elevation','source_sha256':sha(a.raw/'dem.tif'),'sha256':sha(out/'dem_on_sentinel.npz'),'crs':m['crs'],'bounds':m['bounds'],'shape':m['shape'],'resampling':'Bilinear to 20 m analysis grid; native ~30 m, not 20 m independent elevation measurements'},indent=2))
regions={'optical':box(78.97,30.80,79.23,31.01),'velocity':box(78.22,32.14,80.30,33.91)}
f=[]
for archive in ('rgi14.zip','rgi15.zip'):
 with zipfile.ZipFile(a.raw/archive) as z:
  def get(ext):return io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith('.'+ext))))
  r=shapefile.Reader(shp=get('shp'),shx=get('shx'),dbf=get('dbf'),encoding='utf-8',encodingErrors='replace')
  for sr in r.iterShapeRecords():
   bb=box(*sr.shape.bbox);matches=[k for k,b in regions.items() if b.intersects(bb)]
   if not matches:continue
   g=shape(sr.shape.__geo_interface__)
   if not g.is_valid:g=make_valid(g)
   if g.geom_type not in ('Polygon','MultiPolygon'):continue
   matches=[k for k in matches if g.intersects(regions[k])]
   if not matches:continue
   d=sr.record.as_dict()
   f.append({'type':'Feature','geometry':mapping(g),'properties':{'id':d['RGIId'],'name':str(d['Name'] or ''),'area_km2':float(d['Area']),'source_date':str(d['BgnDate']),'windows':matches}})
p=out/'rgi62_subset.geojson';p.write_text(json.dumps({'type':'FeatureCollection','features':f},separators=(',',':')))
(out/'rgi62_subset_metadata.json').write_text(json.dumps({'source':'RGI 6.2 South Asia West (14) and East (15)','source_url':'https://cluster.klima.uni-bremen.de/~oggm/rgi/rgi62.zip','inner_archives':['14_rgi62_SouthAsiaWest.zip','15_rgi62_SouthAsiaEast.zip'],'source_sha256':{n:sha(a.raw/n) for n in ['rgi14.zip','rgi15.zip']},'sha256':sha(p),'counts':{k:sum(k in x['properties']['windows'] for x in f) for k in regions},'definition':'Full reference polygons intersecting study windows; invalid polygons repaired, non-polygon geometries omitted. Older extents, not current outlines.'},indent=2))
print('DEM finite',np.isfinite(arr).sum(),'outline counts',len(f))

"""Extract the exact historical source polygon; no current shoreline implied."""
import argparse,hashlib,json,io,zipfile
from pathlib import Path
import shapefile
from rasterio.crs import CRS
from rasterio.warp import transform_geom
from shapely.geometry import shape,mapping
p=argparse.ArgumentParser();p.add_argument('--zip',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
raw=a.zip.read_bytes()
if hashlib.md5(raw).hexdigest()!='abd64cb0a4a3584954e6ba1c04465c94':raise ValueError('Unexpected Hi-MAG archive')
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 pre='Hi-MAG database/Hi_MAG_database_2017';r=shapefile.Reader(shp=io.BytesIO(z.read(pre+'.shp')),shx=io.BytesIO(z.read(pre+'.shx')),dbf=io.BytesIO(z.read(pre+'.dbf')));crs=CRS.from_wkt(z.read(pre+'.prj').decode())
 xs=[]
 for sr in r.iterShapeRecords():
  q=sr.record.as_dict()
  if q['GL_ID']!='GL086925E27898N':continue
  g=shape(sr.shape.__geo_interface__)
  if g.is_empty or not g.is_valid:raise ValueError('Invalid reference polygon')
  geo=transform_geom(crs,'EPSG:4326',mapping(g));xs.append({'type':'Feature','geometry':geo,'properties':{'lake_id':q['GL_ID'],'year':2017,'area_m2':q['GL_Area'],'source_elevation_m':q['GL_Elev'],'lake_type':q['GL_Type'],'source':'Hi-MAG 2017; Chen et al. 2021; CC BY 4.0; doi:10.5281/zenodo.4275164'}})
if len(xs)!=1:raise ValueError('Expected one unique source polygon')
a.output.mkdir(parents=True,exist_ok=True);out=a.output/'imja_reference.geojson';out.write_text(json.dumps({'type':'FeatureCollection','features':xs}));(a.output/'imja_reference.json').write_text(json.dumps({'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'source_archive_md5':hashlib.md5(raw).hexdigest(),'source':'https://doi.org/10.5281/zenodo.4275164','definition':'Historical reference shoreline from 2017; not current water extent.'},indent=2));print(xs[0]['properties'])

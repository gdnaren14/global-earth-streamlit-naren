"""Derive a complete Hi-MAG source-row point inventory; retain duplicate IDs."""
import argparse,hashlib,io,json,sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np,pandas as pd,shapefile
from shapely.geometry import shape
from rasterio.crs import CRS
from rasterio.warp import transform
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10b import ARCH
p=argparse.ArgumentParser();p.add_argument('zip',type=Path);a=p.parse_args();b=a.zip.read_bytes()
if hashlib.md5(b).hexdigest()!='abd64cb0a4a3584954e6ba1c04465c94':raise ValueError('Hi-MAG archive checksum mismatch')
rows=[];stats=[]
with ZipFile(io.BytesIO(b)) as z:
 for year in range(2008,2018):
  pre=f'Hi-MAG database/Hi_MAG_database_{year}'
  crs=CRS.from_wkt(z.read(pre+'.prj').decode())
  r=shapefile.Reader(shp=io.BytesIO(z.read(pre+'.shp')),dbf=io.BytesIO(z.read(pre+'.dbf')),shx=io.BytesIO(z.read(pre+'.shx')))
  local=[]
  for j,sr in enumerate(r.iterShapeRecords()):
   q=sr.record.as_dict();g=shape(sr.shape.__geo_interface__)
   if g.is_empty:raise ValueError('Empty source geometry')
   c=g.centroid
   local.append({'year':year,'source_row':j,'lake_id':q['GL_ID'],'type':q['GL_Type'],'area_m2':q['GL_Area'],'elevation_m':q['GL_Elev'],'glacier_distance_m':q['Distance'],'subregion':q['GL_SubR'],'perimeter_m':q['GL_Peri'],'x':c.x,'y':c.y,'valid_geometry':g.is_valid})
  lon,lat=transform(crs,'EPSG:4326',[v['x'] for v in local],[v['y'] for v in local])
  for v,x,y in zip(local,lon,lat):v.update(lon=x,lat=y)
  rows.extend(local);print(year,len(local),flush=True)
d=pd.DataFrame(rows);assert (d.area_m2>0).all();assert not d.duplicated(['year','source_row']).any()
out=ARCH/'himag_2008_2017.csv.gz';ARCH.mkdir(parents=True,exist_ok=True);d.to_csv(out,index=False,compression={'method':'gzip','compresslevel':6,'mtime':0})
m={'dataset':'Hi-MAG v3.0 annual 30-m HMA glacial lakes 2008–2017, Chen et al. 2021','doi':'10.5281/zenodo.4275164','paper':'10.5194/essd-13-741-2021','license':'CC BY 4.0','source_url':'https://zenodo.org/api/records/4275164/files/Hi-MAG%20database.zip/content','source_md5':hashlib.md5(b).hexdigest(),'source_sha256':hashlib.sha256(b).hexdigest(),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'rows':len(d),'counts_by_year':d.groupby('year').size().to_dict(),'definition':'All annual source records with source DBF area and elevation; projected geometry centroids transformed from original Albers to WGS84. Duplicate IDs retained. Not current lake outlines.'}
(ARCH/'himag_metadata.json').write_text(json.dumps(m,indent=2));print(m,flush=True)

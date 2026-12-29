"""Descriptive comparisons of analyst-reviewed spatial observations."""
import json,math
import numpy as np
import pandas as pd
from shapely.geometry import shape,mapping
from shapely.ops import unary_union
from rasterio.crs import CRS
from rasterio.warp import transform_geom
def polygons(doc):
 if not isinstance(doc,dict):raise ValueError('GeoJSON object required')
 if doc.get('crs'):raise ValueError('Use RFC7946 GeoJSON (WGS84 lon/lat without alternate CRS)')
 if doc.get('type')=='FeatureCollection':
  gs=[f.get('geometry') for f in doc['features']]
 elif doc.get('type')=='Feature':gs=[doc.get('geometry')]
 else:gs=[doc]
 if not 1<=len(gs)<=500:raise ValueError('Select 1..500 reviewed polygons for a local area')
 shapes=[]
 for g in gs:
  if not isinstance(g,dict) or g.get('type') not in ('Polygon','MultiPolygon'):raise ValueError('Polygon or MultiPolygon required')
  z=shape(g)
  if z.is_empty or not z.is_valid or z.area<=0:raise ValueError('Invalid polygon, repair in GIS before use')
  w,s,e,n=z.bounds
  if not (-180<=w<e<=180 and -90<=s<n<=90) or e-w>10 or n-s>10:raise ValueError('Local polygon extent <=10 degrees; split dateline-crossing geometry')
  shapes.append(z)
 return unary_union(shapes)
def compare_area(before,after,first_date,last_date):
 if pd.Timestamp(first_date)>=pd.Timestamp(last_date):raise ValueError('End must follow start')
 a,b=polygons(before),polygons(after); all_shape=a.union(b)
 w,s,e,n=all_shape.bounds
 if e-w>10 or n-s>10 or a.disjoint(b):raise ValueError('Require overlapping local outlines for the same site, total span <=10 degrees')
 # Local Lambert azimuthal equal-area, preserving metric scale for local polygons.
 crs=CRS.from_string(f'+proj=laea +lat_0={(s+n)/2} +lon_0={(w+e)/2} +datum=WGS84 +units=m +no_defs')
 aa,bb=[shape(transform_geom('EPSG:4326',crs,mapping(g))) for g in (a,b)]
 if not aa.is_valid or not bb.is_valid:raise ValueError('Invalid projected geometry')
 km2=lambda x:x.area/1e6
 x,y=km2(aa),km2(bb)
 return {'before_km2':x,'after_km2':y,'net_km2':y-x,'percent':100*(y-x)/x,'lost_km2':km2(aa.difference(bb)),'gained_km2':km2(bb.difference(aa)),'overlap_km2':km2(aa.intersection(bb)),'before_date':str(first_date),'after_date':str(last_date),'projection':str(crs)}
def elevations(d,first,last):
 required={'site_id','date','height_m','datum'}
 if not required<=set(d):raise ValueError('Expected columns: site_id,date,height_m,datum')
 t=d[list(required)].copy();t['date']=pd.to_datetime(t.date,utc=True,errors='raise').dt.date
 t['height_m']=pd.to_numeric(t.height_m,errors='raise')
 if t.site_id.isna().any() or t.datum.isna().any() or not np.isfinite(t.height_m).all() or (t.datum.astype(str).str.strip()=='').any():raise ValueError('Missing site, height or datum')
 if t.duplicated(['site_id','date']).any():raise ValueError('Duplicate site/date; pre-aggregate by valid methodology')
 a,b=pd.Timestamp(first).date(),pd.Timestamp(last).date()
 if a>=b:raise ValueError('End must follow start')
 f=t[t.date==a].merge(t[t.date==b],on='site_id',suffixes=('_before','_after'),validate='one_to_one')
 if f.empty:raise ValueError('No matched sites')
 if not (f.datum_before==f.datum_after).all():raise ValueError('Vertical datum mismatch')
 f['change_m']=f.height_m_after-f.height_m_before
 z=f.change_m.to_numpy();med=float(np.median(z));mad=float(np.median(np.abs(z-med)))
 return f,{'count':len(f),'median_m':med,'MAD_m':mad,'mean_m':float(z.mean())}

"""HydroBASINS level 6 upstream routing, linked RGI7 reference inventory."""
from collections import defaultdict
import json
import hashlib
import numpy as np
import pandas as pd
from shapely import contains_xy, union_all
from shapely.geometry import Point, shape, mapping
from . import ARCH
HYDRO_URL='https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev06_v1c.zip'
# Names refer to regional study catchments selected via approximate river-location anchors.
SPECS=[
 ('indus','Indus','Kotri',25.36,68.32,4060033640),
 ('ganga','Ganga','Farakka',24.80,87.93,4060940160),
 ('brahmaputra','Brahmaputra','Dhubri',26.02,89.98,4060900680),
 ('sutlej','Sutlej','Ropar',30.97,76.51,4060729890),
 ('chenab','Chenab','Akhnoor',32.90,74.73,4060729330),
 ('jhelum','Jhelum','Mangla',33.14,73.65,4060729320),
 ('yamuna','Yamuna','Prayagraj vicinity',25.45,81.72,4060911460),
 ('koshi','Koshi','Chatara',26.87,87.17,4060900840),
 ('gandaki','Gandaki','Devghat',27.72,84.43,4060905060),
 ('karnali','Karnali','Chisapani',28.64,81.28,4060839990),
 ('namco','Nam Co internal drainage','Nam Co lake',30.70,90.60,4060050910),
 ('yarlung','Upper Yarlung Tsangpo','Nuxia vicinity',29.46,94.57,4060769470),
 ('punatsang','Punatsang Chhu','Wangdue vicinity',27.48,89.90,4060900670),
 ('mangde','Mangde Chhu','Trongsa vicinity',27.49,90.51,4060866220),
]
GROUPS={
 'indus':['indus'],'ganga':['ganga'],'brahmaputra':['brahmaputra'],
 'sutlej':['sutlej'],'chenab_jhelum':['chenab','jhelum'],'yamuna':['yamuna'],
 'nepal':['koshi','gandaki','karnali'],'tibet':['namco','yarlung'],
 'bhutan':['punatsang','mangde']}
def upstream(records,outlet):
 if outlet not in records:raise ValueError('Unknown sub-basin')
 reverse=defaultdict(list)
 for k,r in records.items():
  # HydroBASINS virtual connections from terminal endorheic sinks are not hydraulic links.
  if int(r.get('ENDO',0))!=2:reverse[int(r['NEXT_DOWN'])].append(k)
 visited=set();stack=[outlet]
 while stack:
  k=stack.pop()
  if k in visited:continue
  visited.add(k);stack.extend(reverse[k])
 return sorted(visited)
def references():
 d=json.loads((ARCH/'basins.geojson').read_text())
 if d['type']!='FeatureCollection':raise ValueError('Expected FeatureCollection')
 result={}
 for f in d['features']:
  p=f['properties'];g=shape(f['geometry'])
  if not g.is_valid or g.is_empty or p['id'] in result:raise ValueError('Invalid basin geometry')
  result[p['id']]=(p,g)
 if set(result)!={x[0] for x in SPECS}:raise ValueError('Missing basin references')
 return result
def union(ids,refs=None):
 refs=refs or references()
 if not ids:raise ValueError('Select a basin')
 return union_all([refs[k][1] for k in ids])
def inventory(ids):
 f=pd.read_csv(ARCH/'basin_glaciers.csv.gz',dtype={'rgi_id':str})
 # Each full-glacier area counted once, even if catchments overlap.
 return f[f.basin_id.isin(ids)].drop_duplicates('rgi_id').reset_index(drop=True)
def summary(ids,refs=None):
 refs=refs or references()
 table=[]
 for k in ids:
  p,_=refs[k]
  x=inventory([k])
  table.append(dict(basin=p['name'],anchor=p['anchor'],latitude=p['lat'],longitude=p['lon'],
    hydrobasins_id=p['hydrobasins_id'],source_upstream_km2=p['up_area_km2'],
    subbasins=len(p['upstream_ids']),rgi_glaciers=len(x),reference_glacier_km2=round(float(x.area_km2.sum()),3),
    endorheic=p['endo']!=0))
 return pd.DataFrame(table)
def build_reference(shp_file,rgi_file,source_zip,out=ARCH):
 import shapefile
 r=shapefile.Reader(str(shp_file));records={};geoms={}
 for sr in r.iterShapeRecords():
  p=sr.record.as_dict();k=int(p['HYBAS_ID']);records[k]=p;geoms[k]=shape(sr.shape.__geo_interface__)
 rgi=pd.read_csv(rgi_file,usecols=['rgi_id','cenlon','cenlat','area_km2','src_date','glac_name'])
 rgi=rgi[rgi.cenlon.between(55,105)&rgi.cenlat.between(15,40)].copy()
 features=[];glaciers=[]
 for key,name,anchor,lat,lon,oid in SPECS:
  if not geoms[oid].covers(Point(lon,lat)):raise ValueError('Anchor no longer inside source polygon')
  ids=upstream(records,oid)
  g=union_all([geoms[i] if geoms[i].is_valid else geoms[i].buffer(0) for i in ids])
  if not g.is_valid or g.is_empty:raise ValueError('Bad union')
  a=sum(records[i]['SUB_AREA'] for i in ids);p=records[oid]
  if abs(a-p['UP_AREA'])>max(10,.005*p['UP_AREA']):raise ValueError(f'Upstream area mismatch {key}: {a} / {p["UP_AREA"]}')
  prop=dict(id=key,name=name,anchor=anchor,lat=lat,lon=lon,hydrobasins_id=oid,upstream_ids=ids,
            up_area_km2=p['UP_AREA'],summed_sub_area_km2=round(a,1),endo=int(p['ENDO']),next_down=int(p['NEXT_DOWN']))
  # Retain full original watershed union, compressed in package.
  features.append(dict(type='Feature',properties=prop,geometry=mapping(g)))
  x=rgi[contains_xy(g,rgi.cenlon.to_numpy(),rgi.cenlat.to_numpy())].copy()
  x.insert(0,'basin_id',key);glaciers.append(x)
 out.mkdir(parents=True,exist_ok=True)
 (out/'basins.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=features),separators=(',',':')))
 pd.concat(glaciers).to_csv(out/'basin_glaciers.csv.gz',index=False,compression={'method':'gzip','mtime':0})
 (out/'basin_provenance.json').write_text(json.dumps(dict(
 source=HYDRO_URL,sha256=hashlib.sha256(source_zip.read_bytes()).hexdigest(),
 reference='Lehner and Grill (2013), HydroBASINS v1c standard Asia level 6; derived upstream unions; https://doi.org/10.1002/hyp.9740',
 license='https://www.hydrosheds.org/products/hydrobasins',
 rgi='RGI Consortium, RGI 7.0, DOI 10.5067/F6JMOVY5NAVZ; centroid-assigned whole glacier reference area, approximately year 2000',
 caution='Study catchments are source sub-basin downstream endpoint networks, not exact anchor gauge catchments or official named river basin/treaty boundaries. Cross-border geography, no jurisdiction claims.'),indent=2))

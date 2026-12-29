"""Reference basin KML, bounded model grid layers and self-contained raster KMZ."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as ET
import numpy as np
from matplotlib import colormaps,colors
from PIL import Image
from . import GE
from . import basins as b, providers as p
NS='http://www.opengis.net/kml/2.2'
ET.register_namespace('',NS)
def node(parent,tag,value=None,**attrs):
 e=ET.SubElement(parent,'{'+NS+'}'+tag,attrs)
 if value is not None:e.text=str(value)
 return e
def document(title,description):
 r=ET.Element('{'+NS+'}kml');d=node(r,'Document');node(d,'name',title);node(d,'description',description);return r,d
def xml(r):return ET.tostring(r,encoding='utf-8',xml_declaration=True)
def placemark(d,name,desc):
 pm=node(d,'Placemark');node(pm,'name',name);node(pm,'description',desc);return pm
def point(pm,x,y):node(node(pm,'Point'),'coordinates',f'{x:.6f},{y:.6f},0')
def ring(parent,tag,coords):
 node(node(node(parent,tag),'LinearRing'),'coordinates',' '.join(f'{x:.6f},{y:.6f},0' for x,y,*_ in coords))
def geometry(parent,g):
 if g.geom_type=='Polygon':
  poly=node(parent,'Polygon');ring(poly,'outerBoundaryIs',g.exterior.coords)
  for hole in g.interiors:ring(poly,'innerBoundaryIs',hole.coords)
 elif g.geom_type in ('MultiPolygon','GeometryCollection'):
  mg=node(parent,'MultiGeometry')
  for part in g.geoms:
   if part.geom_type in ('Polygon','MultiPolygon','GeometryCollection'):geometry(mg,part)
def archive(kml,assets=None):
 f=BytesIO()
 with ZipFile(f,'w',ZIP_DEFLATED) as z:
  z.writestr('doc.kml',kml)
  for name,payload in (assets or {}).items():z.writestr(name,payload)
 return f.getvalue()
def basin_kmz(ids):
 refs=b.references();summary=b.summary(ids,refs).set_index('basin')
 r,d=document('Himalayan drainage study catchments','HydroBASINS v1c standard Asian level 6 upstream polygons, excluding virtual links from endorheic sinks. Anchor is not exact outlet. RGI7 circa-2000 reference; not live glacial extent. Lehner and Grill (2013).')
 style=node(d,'Style',id='basin');node(node(style,'LineStyle'),'color','ff34b9fe');node(style.find('{'+NS+'}LineStyle'),'width',2);node(node(style,'PolyStyle'),'color','4235b4ff')
 for k in ids:
  prop,g=refs[k];s=summary.loc[prop['name']]
  f=node(d,'Folder');node(f,'name',prop['name'])
  pm=placemark(f,prop['name'],f"HydroBASINS selected ID {prop['hydrobasins_id']}; source upstream area {prop['up_area_km2']} km². RGI7 centroid assigned glacier count {s.rgi_glaciers}; reference full-glacier area {s.reference_glacier_km2:.2f} km². Overlap between nested basins. Display geometry simplified at 0.005°.")
  node(pm,'styleUrl','#basin');geometry(pm,g.simplify(.005,preserve_topology=True))
  pm=placemark(f,prop['anchor']+' — approximate anchor','Anchor used to identify source sub-basin, not calibrated gauge or exact model outlet.');point(pm,prop['lon'],prop['lat'])
 return archive(xml(r))
def raster_kmz(title,desc,x,y,a,cmap,upper):
 r,d=document(title,desc+f' Display range 0–{upper:g}, larger values saturated; missing transparent.')
 aa=np.asarray(a,float);rgba=(colormaps[cmap](colors.Normalize(0,upper,clip=True)(np.nan_to_num(aa,nan=0)))*255).astype('uint8');rgba[...,3]=np.where(np.isfinite(aa),210,0)
 png=BytesIO();Image.fromarray(rgba,'RGBA').save(png,format='PNG')
 g=node(d,'GroundOverlay');node(g,'name',title);node(node(g,'Icon'),'href','overlay.png');ll=node(g,'LatLonBox');dx=(x[1]-x[0])/2;dy=abs(y[1]-y[0])/2
 for tag,val in [('north',y[0]+dy),('south',y[-1]-dy),('east',x[-1]+dx),('west',x[0]-dx)]:node(ll,tag,float(val))
 return archive(xml(r),{'overlay.png':png.getvalue()})
def river_kml(record):
 r,d=document('GloFAS modeled point discharge','Nearby high-flow model grid candidates selected inside reference catchments, not gauges or independently verified channels. Selection biased to high flow. '+record['retrieved_utc'])
 for g in record['grids']:
  # For a recent date, use the final date on or before retrieval UTC; forecasts remain in Streamlit.
  target=record['retrieved_utc'][:10];ii=max([i for i,t in enumerate(g['dates']) if t<=target],default=0)
  q=g['discharge_m3s'][ii]
  pm=placemark(d,g['id']+' modeled grid',f"{g['dates'][ii]}: {q if q is not None else 'missing'} m³/s. Not actual gauge flow; verify channel location.")
  point(pm,g['lon'],g['lat'])
 return xml(r)
def snow_kmz(record):return raster_kmz('GFS snow water equivalent '+record['valid_date'],'NOAA GFS 00 UTC f000 model analysis, mm water equivalent; not observed snow or glacier storage.',np.array(record['lon']),np.array(record['lat']),record['fields']['swe'],'Blues',500)
def rain_kmz(day):
 m,x,y,a=p.load_precip_file(p.available_precip()[day])
 return raster_kmz('CHIRPS v3 SAT daily rainfall '+day,m['product'],x,y,a,'YlGnBu',100)
def network(remote=False):
 r,d=document('Himalayan river basin monitoring','Reference catchments and latest validated model/precipitation layers. GitHub raw links work after upload to main and public read access.')
 for title,name in [('Study catchments','himalayan_basins.kmz'),('NOAA model SWE','snow_water_equivalent.kmz'),('CHIRPS latest published day','satellite_rainfall.kmz'),('Modeled river grid points','river_grid_discharge.kml')]:
  n=node(d,'NetworkLink');node(n,'name',title);node(n,'visibility',int(name=='himalayan_basins.kmz'));l=node(n,'Link')
  node(l,'href',('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/glacier_live_v10d/' if remote else '')+name)
  if remote:node(l,'refreshMode','onInterval');node(l,'refreshInterval',3600)
 return xml(r)
def generate():
 GE.mkdir(parents=True,exist_ok=True);p.atomic(GE/'himalayan_basins.kmz',basin_kmz(list(b.references())))
 for name,ids in b.GROUPS.items():p.atomic(GE/(name+'_basins.kmz'),basin_kmz(ids))
 r,_=p.load_snow();p.atomic(GE/'snow_water_equivalent.kmz',snow_kmz(r))
 day=max(p.available_precip());p.atomic(GE/'satellite_rainfall.kmz',rain_kmz(day))
 r,_=p.load_river();p.atomic(GE/'river_grid_discharge.kml',river_kml(r))
 p.atomic(GE/'network_links.kml',network());p.atomic(GE/'network_links_remote.kml',network(True))
 return sorted(x.name for x in GE.iterdir())

"""KMZ with observed/provider inputs and reference geometries, never fictitious flood polygons."""
from xml.etree.ElementTree import Element,SubElement,tostring
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
import io
from . import GE
from .science import basins,point_table,discharge_table,viirs,historical_events,basin_inventory
from .io import get
NS='http://www.opengis.net/kml/2.2'
def tag(p,t,v=None):
 a=SubElement(p,t)
 if v is not None:a.text=str(v)
 return a
def point(p,name,x,y,desc):
 f=tag(p,'Placemark');tag(f,'name',name);tag(f,'description',desc);q=tag(f,'Point');tag(q,'coordinates',f'{x},{y},0')
def ring(parent,name,coords):
 q=tag(tag(parent,name),'LinearRing');tag(q,'coordinates',' '.join(f'{x},{y},0' for x,y,*_ in coords))
def polygon(p,name,g,desc):
 f=tag(p,'Placemark');tag(f,'name',name);tag(f,'description',desc);tag(f,'styleUrl','#study')
 multi=tag(f,'MultiGeometry')
 for pp in ([g] if g.geom_type=='Polygon' else g.geoms):
  q=tag(multi,'Polygon');ring(q,'outerBoundaryIs',pp.exterior.coords)
  for r in pp.interiors:ring(q,'innerBoundaryIs',r.coords)
def kmz(include_private=False):
 root=Element('kml',xmlns=NS);d=tag(root,'Document');tag(d,'name','GLO V1.0H – Himalayan river basins')
 tag(d,'description','Hydrological research and satellite rendered imagery. No official warning or verified inundation probability. Geographic study catchments, not jurisdiction boundaries.')
 style=SubElement(d,'Style',id='study');a=tag(style,'LineStyle');tag(a,'color','ffdec664');tag(a,'width',1.6)
 a=tag(style,'PolyStyle');tag(a,'color','3051c9ec')
 folder=tag(d,'Folder');tag(folder,'name','Historical study catchments (HydroBASINS)')
 for id in ('indus','ganga','brahmaputra','yarlung','koshi','gandaki','karnali'):
  p,g=basins()[id];polygon(folder,p['name'],g.simplify(.004,preserve_topology=True),'Prior HydroBASINS v1c study catchment, upstream sub-basins at approximate anchor; Lehner & Grill 2013. Not exact gauge catchment or political border.')
 if include_private:
  from .private_teesta import private_geometry
  ref=private_geometry()
  if not ref:raise ValueError('Enable private basin flag and acquire local cache first')
  p,g=ref;polygon(folder,p['name'],g,p['attribution'])
 folder=tag(d,'Folder');tag(folder,'name','GloFAS returned model grid points')
 for _,r in point_table().iterrows():
  a=discharge_table(r.basin_id)
  desc='Modeled discharge, not gauge measurement. Returned model grid. '
  if not a.empty:desc+=str(a.iloc[-1].date.date())+' final model date: '+str(a.iloc[-1].river_discharge)+' m³/s.'
  point(folder,r.label,r.grid_lon,r.grid_lat,desc)
 folder=tag(d,'Folder');tag(folder,'name','Historical GDACS flood event center points')
 events,_=historical_events()
 for _,r in events.iterrows():point(folder,r['name'],r.longitude,r.latitude,f'{r.start_date}; reported event centre, not inundation outline; {r.source_url}')
 image,m=viirs();buf=io.BytesIO()
 if image is not None:
  g=tag(d,'GroundOverlay');tag(g,'name','NASA VIIRS flood layer — '+m['requested_date']);tag(g,'description',m['definition']);tag(tag(g,'Icon'),'href','viirs.png');box=tag(g,'LatLonBox')
  for k,v in zip(['north','south','east','west'],[m['bbox'][3],m['bbox'][1],m['bbox'][2],m['bbox'][0]]):tag(box,k,v)
 with ZipFile(buf,'w',ZIP_DEFLATED) as z:
  z.writestr('doc.kml',tostring(root,encoding='utf-8',xml_declaration=True))
  if image is not None:z.writestr('viirs.png',image)
 return buf.getvalue()
def write():
 GE.mkdir(parents=True,exist_ok=True);p=GE/'himalayan_basin_observatory.kmz';p.write_bytes(kmz());return p
if __name__=='__main__':print(write())

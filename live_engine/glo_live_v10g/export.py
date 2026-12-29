"""Google Earth layer export; no scenario geography or warning levels."""
from xml.etree.ElementTree import Element,SubElement,tostring
from zipfile import ZipFile,ZIP_DEFLATED
from pathlib import Path
import io,datetime
from . import GE
from .science import archive,events,local_connectivity,coords
from .io import get
NS='http://www.opengis.net/kml/2.2'
def tag(p,t,v=None):
 e=SubElement(p,t)
 if v is not None:e.text=str(v)
 return e
def point(folder,name,lon,lat,desc):
 p=tag(folder,'Placemark');tag(p,'name',name);tag(p,'description',desc);q=tag(p,'Point');tag(q,'coordinates',f'{lon},{lat},0')
def line(folder,name,xy,desc,style='#river'):
 p=tag(folder,'Placemark');tag(p,'name',name);tag(p,'description',desc);tag(p,'styleUrl',style)
 q=tag(p,'LineString');tag(q,'tessellate','1');tag(q,'coordinates',' '.join(f'{x},{y},0' for x,y,*_ in xy))
def doc(include_private=False):
 root=Element('kml',xmlns=NS);d=tag(root,'Document');tag(d,'name','GLO V1.0G — hydrology research')
 tag(d,'description','Historical inventories, modeled discharge grid locations and terrain research. No predicted inundation, hazard zones or official alerts.')
 for name,color,width in [('river','ffecb74e',2),('reference','ff40d8ff',2),('route','ff48adff',3)]:
  s=SubElement(d,'Style',id=name);l=tag(s,'LineStyle');tag(l,'color',color);tag(l,'width',width)
 f=tag(d,'Folder');tag(f,'name','Historical GLOF catalogue')
 for _,r in events().iterrows():point(f,'GLOF '+str(r.source_id),r.longitude,r.latitude,f'Reported historical event; {r.date}; source {r.source_sheet}; location and dates may be uncertain.')
 f=tag(d,'Folder');tag(f,'name','GloFAS model grid points (not gauges)')
 rows=(get('flood') or {}).get('rows',[]);latest={}
 for r in rows:latest[r['site']]=r
 for r in latest.values():point(f,r['site'],r['grid_longitude'],r['grid_latitude'],'Model grid; final returned date '+r['date']+'; '+str(r['discharge_m3_s'])+' m³/s. Not a gauge or confirmed river reach.')
 f=tag(d,'Folder');tag(f,'name','Imja terrain reference')
 ref=archive('imja_reference.geojson')['features'][0]['geometry']
 if ref['type']=='Polygon':
  for xy in ref['coordinates']:line(f,'Historical outline',xy,'Historical reference boundary; not current water extent.','#reference')
 data,z,m,dr,mask,clipped,route=local_connectivity()
 line(f,'DSM-derived local drainage',coords(m,route),'Priority-flood D8 surface route; clipping and DSM error; not flow forecast.','#route')
 for _,r in data.iterrows():point(f,r.glacier_id,r.longitude,r.latitude,'Historical RGI outline representative point; optional terrain route, not confirmed hydraulic connectivity.')
 f=tag(d,'Folder');tag(f,'name','SWOT provider lake segments — identity unverified')
 for p in (get('swot') or {}).get('packets',[]):
  if p.get('latitude') is not None and p.get('longitude') is not None:point(f,p['id'],p['longitude'],p['latitude'],str(p.get('label'))+'; PLD identity not verified; WSE not discharge.')
 if include_private:
  from .network import network,ATTR
  n=network()
  if not n:raise ValueError('Run private HydroRIVERS acquisition first')
  f=tag(d,'Folder');tag(f,'name','HydroRIVERS private extracted layer');tag(f,'description',ATTR)
  for a in n['features']:
   g=a['geometry'];groups=[g['coordinates']] if g['type']=='LineString' else g['coordinates']
   for xy in groups:line(f,'Reach '+str(a['properties']['HYRIV_ID']),xy,ATTR)
 return tostring(root,encoding='utf-8',xml_declaration=True)
def kmz(include_private=False):
 b=io.BytesIO()
 with ZipFile(b,'w',ZIP_DEFLATED) as z:z.writestr('doc.kml',doc(include_private))
 return b.getvalue()
def write():
 GE.mkdir(parents=True,exist_ok=True);p=GE/'himalayan_hydrology_review.kmz';p.write_bytes(kmz());return p
if __name__=='__main__':print(write())

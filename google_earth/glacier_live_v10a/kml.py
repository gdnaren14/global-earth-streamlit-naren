"""KML/KMZ generation with provider provenance and bounded display exports."""
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as ET
from shapely.geometry import shape
import math
NS='http://www.opengis.net/kml/2.2'
ET.register_namespace('',NS)
def node(p,tag,value=None,**kwargs):
 e=ET.SubElement(p,'{'+NS+'}'+tag,kwargs)
 if value is not None:e.text=str(value)
 return e
def doc(name,desc=''):
 r=ET.Element('{'+NS+'}kml');d=node(r,'Document');node(d,'name',name);node(d,'description',desc);return r,d
def result(r):return ET.tostring(r,encoding='utf-8',xml_declaration=True)
def placemark(d,name,desc=''):
 p=node(d,'Placemark');node(p,'name',name);node(p,'description',desc);return p
def pt(p,lon,lat):node(node(p,'Point'),'coordinates',f'{lon:.6f},{lat:.6f},0')
def coord(points):return ' '.join(f'{x:.6f},{y:.6f},0' for x,y,*_ in points)
def geom(p,g):
 if g.geom_type=='Point':pt(p,g.x,g.y)
 elif g.geom_type=='LineString':node(node(p,'LineString'),'coordinates',coord(g.coords))
 elif g.geom_type=='Polygon':
  a=node(p,'Polygon');node(node(node(a,'outerBoundaryIs'),'LinearRing'),'coordinates',coord(g.exterior.coords))
  for ring in g.interiors:node(node(node(a,'innerBoundaryIs'),'LinearRing'),'coordinates',coord(ring.coords))
 elif g.geom_type.startswith('Multi') or g.geom_type=='GeometryCollection':
  a=node(p,'MultiGeometry');[geom(a,x) for x in g.geoms]
def kmz(data):
 b=BytesIO()
 with ZipFile(b,'w',ZIP_DEFLATED) as z:z.writestr('doc.kml',data)
 return b.getvalue()
def inventory(d,title):
 r,a=doc(title,'RGI 7 reference glacier centroids and whole-glacier area, approximately year 2000; not current extents.')
 style=node(a,'Style',id='ice');icon=node(style,'IconStyle');node(icon,'color','ffffd57e');node(icon,'scale',.55);node(node(style,'LabelStyle'),'scale',0)
 for x in d.itertuples(index=False):
  p=placemark(a,x.glac_name or x.rgi_id, f'RGI ID: {x.rgi_id}\nGLIMS ID: {x.glims_id}\nReference area: {x.area_km2:.5f} km²\nSource date: {x.src_date}\nRGI region: {x.o1region}\nHMA map-source label: {x.admin_country} / {x.admin_region}\nReference inventory centroid, not a live ice boundary.')
  node(p,'styleUrl','#ice');pt(p,x.cenlon,x.cenlat)
 return kmz(result(r))
def catalogue(d):
 r,a=doc('Glacier satellite catalogue footprints / tracks','Bounded acquisition metadata only; not glacier outlines or observations of change. Missing/invalid geometry omitted.')
 for packet in d.get('packets',[]):
  f=node(a,'Folder');node(f,'name',packet['region']+' — '+packet['source']+' — '+packet['status'])
  for row in packet['rows']:
   if not row.get('geometry'):continue
   p=placemark(f,row['name'],f"{packet['source']}\nAcquisition: {row['start']} to {row.get('end')}\nRetrieved: {packet.get('retrieved')}\n{row.get('link') or ''}")
   geom(p,shape(row['geometry']))
 return result(r)
def style_points(a,styles):
 for name,color in styles.items():
  st=node(a,'Style',id=name);icon=node(st,'IconStyle');node(icon,'color',color);node(icon,'scale',.65);node(node(st,'LabelStyle'),'scale',0)
def velocity_sample(points,meta):
 r,a=doc('ITS_LIVE surface-motion sample','Sparse display sample of quality-filtered surface-motion pixels, NOT glacier-masked; not a glacier mean or warning. '+str(meta))
 style_points(a,{'slow':'fffa9c54','moderate':'ff30dcff','fast':'ff2a3bff'})
 for x in points:
  p=placemark(a,f"{x['speed_m_per_year']:.0f} m/year",f"Annualized image-pair velocity; error {x['error_m_per_year']:.0f} m/year")
  node(p,'styleUrl','#'+('slow' if x['speed_m_per_year']<100 else 'moderate' if x['speed_m_per_year']<500 else 'fast'));pt(p,x['lon'],x['lat'])
 return kmz(result(r))
def mass_grid(d,year,title):
 r,a=doc(title,f'WGMS annual modeled 0.5 degree cells, hydrological end-year {year}. Cell-centre values; not individual glacier measurements.')
 style_points(a,{'loss':'ff2338db','gain':'ffe1a62b','zero':'ffaaaaaa'})
 for x in d.itertuples():
  p=placemark(a,f'{x.mwe:.3f} m w.e.',f'Year {year}; mass change {x.gt:.6f} Gt; m w.e. {x.mwe:.3f} ± {x.mwe_sigma:.3f}; area {x.area_km2:.3f} km²')
  node(p,'styleUrl','#'+('loss' if x.mwe<0 else 'gain' if x.mwe>0 else 'zero'));pt(p,x.longitude,x.latitude)
 return kmz(result(r))
def network(files,remote=False):
 r,a=doc('Glacier monitoring layers','Downloadable reference inventory and satellite acquisition metadata. Enable one large inventory region at a time.')
 for label,name in files:
  p=node(a,'NetworkLink');node(p,'name',label);node(p,'visibility',0);l=node(p,'Link')
  node(l,'href',('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/glacier_live_v10a/' if remote else '')+name)
  if remote:node(l,'refreshMode','onInterval');node(l,'refreshInterval',3600)
 return result(r)

def outlines(a,b,first,last):
 r,d=doc('Reviewed outline comparison','User-provided dated WGS84 geometry; not an official warning.')
 for geom_obj,label in ((a,first),(b,last)):
  p=placemark(d,str(label));geom(p,geom_obj)
 return kmz(result(r))

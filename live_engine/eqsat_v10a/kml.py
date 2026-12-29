"""Google Earth exports: actual catalogue footprints, not inferred deformation."""
from pathlib import Path
from xml.etree import ElementTree as E
from . import catalogue as c,ground as g
NS='http://www.opengis.net/kml/2.2';E.register_namespace('',NS)
def tag(n):return '{'+NS+'}'+n
def add(p,n,text=None):
 q=E.SubElement(p,tag(n))
 if text is not None:q.text=str(text)
 return q
def document(name,description):
 k=E.Element(tag('kml'));d=add(k,'Document');add(d,'name',name);add(d,'description',description);return k,d
def xml(k):
 return E.tostring(k,encoding='utf-8',xml_declaration=True)
def point(folder,lon,lat,name,desc):
 pm=add(folder,'Placemark');add(pm,'name',name);add(pm,'description',desc);add(add(pm,'Point'),'coordinates',f'{lon},{lat},0')
def polygon(folder,poly):
 p=add(folder,'Polygon');add(p,'tessellate','1')
 for i,ring in enumerate(poly):
  bound=add(p,'outerBoundaryIs' if i==0 else 'innerBoundaryIs');lr=add(bound,'LinearRing')
  add(lr,'coordinates',' '.join(f'{x},{y},0' for x,y in ring))
def footprints(d,source_filter=None,region_filter=None):
 k,doc=document('Earthquake satellite catalogue footprints','Provider imagery/product footprints, not displacement, damage, earthquake shake area or forecasts. Catalogue checked '+d['checked_utc'])
 for key,color in [('SAR','7fff6b17'),('InSAR','7fbd4c84'),('Optical','7f279461')]:
  st=add(doc,'Style');st.set('id',key);line=add(st,'LineStyle');add(line,'color',color);add(line,'width',1.5)
  p=add(st,'PolyStyle');add(p,'color','16'+color[2:])
 for a in d['areas']:
  if region_filter and a['id']!=region_filter:continue
  ff=add(doc,'Folder');add(ff,'name',a['label']);add(ff,'visibility','0')
  if a['event']:
   ev=a['event'];point(ff,ev['lon'],ev['lat'],f"{ev['source']} M {ev['mag']} report",ev['time_utc']+' '+ev['url'])
  else:point(ff,*a['center'],'Study reference point','No event anchor in selected catalogue window.')
  for p in d['packets']:
   if p['region_id']!=a['id'] or (source_filter and p['source'] not in source_filter):continue
   f=add(ff,'Folder');add(f,'name',c.SOURCES[p['source']]['title']+' — '+p['status']);add(f,'visibility','0')
   for r in p['rows']:
    pm=add(f,'Placemark');add(pm,'name',r['id']);add(pm,'description',f"{r['platform']} | {r['product']} | {r['start_utc']} to {r['end_utc']} | {c.relation(r,a['event'])} | retrieved {p['retrieved_utc']} | {r['url']}")
    add(pm,'styleUrl','#'+c.SOURCES[r['source']]['family'])
    ts=add(pm,'TimeSpan');add(ts,'begin',r['start_utc']);add(ts,'end',r['end_utc'])
    mg=add(pm,'MultiGeometry')
    for poly in r['polygons']:polygon(mg,poly)
 return xml(k)
def network():
 k,d=document('Satellite and seismic monitoring links','USGS direct live event link; satellite catalogues refresh from public repository snapshots (scheduled).')
 for label,url,seconds in [('USGS past day earthquakes','https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.kml',60),
 ('Satellite SAR footprints','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqsat_v10a/sar_footprints.kml',900),
 ('Satellite optical footprints','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqsat_v10a/optical_footprints.kml',900),
 ('Interferogram product footprints','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqsat_v10a/insar_footprints.kml',900)]:
  n=add(d,'NetworkLink');add(n,'name',label);add(n,'visibility','0');l=add(n,'Link');add(l,'href',url);add(l,'refreshMode','onInterval');add(l,'refreshInterval',seconds)
 return xml(k)
def export(d,root=None):
 root=root or c.ROOT/'google_earth/eqsat_v10a'
 for name,families in [('all_footprints.kml',None),('sar_footprints.kml',{'SAR'}),('optical_footprints.kml',{'Optical'}),('insar_footprints.kml',{'InSAR'})]:
  sources={s for s,v in c.SOURCES.items() if v['family'] in families} if families else None
  g.atomic(root/name,footprints(d,sources))
 g.atomic(root/'live_satellite_network.kml',network())

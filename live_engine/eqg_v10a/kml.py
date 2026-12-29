from pathlib import Path
from xml.etree import ElementTree as E
from xml.sax.saxutils import escape
from io import BytesIO
import zipfile,math
from . import events as e,glaciers as g
NS='http://www.opengis.net/kml/2.2';E.register_namespace('',NS)
DIR=e.ROOT/'google_earth/eqg_v10a'
def t(n):return '{'+NS+'}'+n
def add(p,n,v=None):
 q=E.SubElement(p,t(n))
 if v is not None:q.text=str(v)
 return q
def doc(name,desc):
 k=E.Element(t('kml'));d=add(k,'Document');add(d,'name',name);add(d,'description',desc);return k,d
def point(p,name,x,y,desc,when=None):
 if not -180<=float(x)<=180 or not -90<=float(y)<=90:raise ValueError('Coordinate outside WGS84')
 m=add(p,'Placemark');add(m,'name',name);add(m,'description',desc)
 if when:add(add(m,'TimeStamp'),'when',when)
 add(add(m,'Point'),'coordinates',f'{x},{y},0')
def xml(k):return E.tostring(k,encoding='utf-8',xml_declaration=True)
def quake_kml(packets,region='Global',hours=168,at=None):
 at=at or e.now();k,d=doc(region+' earthquake reports','Source-specific reported events only; not an early warning or prediction. Empty results do not establish absence of seismicity. Filtered at '+e.iso(at))
 for o,label in packets:
  if not o:continue
  f=add(d,'Folder');add(f,'name',o['source']+' • '+o['key']+' • '+label);add(f,'description',f"Fetched {o['retrieved_utc']}; provider time {o['provider_generated_utc']}; {o['coverage']}")
  for r in e.filter_events(o,region,hours,at=at):
   point(f,f"M {r['mag']} · {r['place']}",r['lon'],r['lat'],f"{r['source']} {r['mag_type']} | depth {r['depth_km']} km | status {r['status']} | {r['url']}",r['time_utc'])
 return xml(k)
def glacier_kmz(d,title):
 # Point inventory, no fabricated boundaries or geometry. Every filtered record included.
 b=BytesIO()
 with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  with z.open('doc.kml','w') as f:
   f.write(('<?xml version="1.0" encoding="utf-8"?>\n<kml xmlns="'+NS+'"><Document><name>'+escape(title)+'</name><description>RGI 7.0 G inventory approximately year 2000; dots are centroids, not outlines. DOI 10.5067/F6JMOVY5NAVZ. Administrative tags use Natural Earth map sources; no sovereignty claim.</description><Style id="ice"><IconStyle><scale>0.55</scale><color>ffffcc66</color></IconStyle><LabelStyle><scale>0</scale></LabelStyle></Style>').encode())
   for r in d.itertuples():
    name=escape(str(r.glac_name or r.rgi_id));desc=escape(f"ID {r.rgi_id} | area {r.area_km2:.6f} km² | source date {r.src_date} | mapped admin {r.admin_country} / {r.admin_region} | disputed area {r.disputed_area or 'not tagged'}")
    f.write(f'<Placemark><name>{name}</name><description>{desc}</description><styleUrl>#ice</styleUrl><Point><coordinates>{r.cenlon:.8f},{r.cenlat:.8f},0</coordinates></Point></Placemark>\n'.encode())
   f.write(b'</Document></kml>')
 return b.getvalue()
def update_quakes(folder=DIR,at=None):
 folder.mkdir(parents=True,exist_ok=True);ps={k:e.load(k) for k in e.TTL}
 for fname,region,keys,hours in [('global_earthquakes.kml','Global',['global'],168),('peru_earthquakes.kml','Peru',['global'],168),('chikkamagaluru_earthquakes.kml','Chikkamagaluru',['local_usgs','ncs'],720)]:
  e.atomic(folder/fname,quake_kml([ps[k] for k in keys],region,hours,at))
 k,d=doc('Live earthquake and glacier links','Direct USGS KML, scheduled regional KML repository snapshots. Regional links need public GitHub assets. Not a warning system.')
 for name,url,seconds in [('USGS worldwide past day (provider direct)','https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.kml',60),('Peru regional snapshot','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqg_v10a/peru_earthquakes.kml',900),('Chikkamagaluru regional snapshot','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqg_v10a/chikkamagaluru_earthquakes.kml',900)]:
  n=add(d,'NetworkLink');add(n,'name',name);add(n,'visibility',0);l=add(n,'Link');add(l,'href',url);add(l,'refreshMode','onInterval');add(l,'refreshInterval',seconds)
 e.atomic(folder/'live_earthquake_network.kml',xml(k))
def update_glaciers(folder=DIR):
 d,_=g.load();folder.mkdir(parents=True,exist_ok=True);k,root=doc('RGI 7 High Mountain Asia','131,762 RGI glacier centroids. Large regions may load slowly; enable one folder at a time.')
 for region,title in g.REGIONS.items():
  name=f'rgi7_region_{region}.kmz';a=d[d.o1region==region];e.atomic(folder/name,glacier_kmz(a,title+' · RGI7'))
  link=add(root,'NetworkLink');add(link,'name',title+' · '+str(len(a))+' entries');add(link,'visibility',0);add(add(link,'Link'),'href',name)
 e.atomic(folder/'glacier_inventory_index.kml',xml(k))

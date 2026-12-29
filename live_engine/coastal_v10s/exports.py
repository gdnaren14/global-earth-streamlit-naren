"""KML/KMZ snapshots: geographic sample cells or explicitly nonlocal summary pins."""
import math,zipfile,os,tempfile,struct,zlib
from xml.etree import ElementTree as E
import numpy as np
from . import providers as p,analysis as a,regions as r
ROOT=p.ROOT/'google_earth/coastal_v10s'
NS='http://www.opengis.net/kml/2.2';E.register_namespace('',NS)
BASE='https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10s/'
def tag(s):return '{'+NS+'}'+s
def sub(parent,key,text=None,**attrs):
    n=E.SubElement(parent,tag(key),attrs)
    if text is not None:n.text=str(text)
    return n
def doc(name,description):
    k=E.Element(tag('kml'));d=sub(k,'Document');sub(d,'name',name);sub(d,'description',description);return k,d
def xml(t):return E.tostring(t,encoding='utf-8',xml_declaration=True)
def style(d,id,c,scale=.5):
    el=sub(d,'Style',id=id);i=sub(el,'IconStyle');sub(i,'color',c);sub(i,'scale',scale);icon=sub(i,'Icon');sub(icon,'href','dot.png')
    l=sub(el,'LabelStyle');sub(l,'scale',0 if scale<.8 else 1)
def point(d,name,x,y,desc,sty,when=None):
    x=float(x);y=float(y)
    if not math.isfinite(x+y) or not -180<=x<=180 or not -90<=y<=90:raise ValueError('Invalid geographic coordinate')
    pm=sub(d,'Placemark');sub(pm,'name',name);sub(pm,'description',desc);sub(pm,'styleUrl','#'+sty)
    if when:sub(sub(pm,'TimeStamp'),'when',when)
    sub(sub(pm,'Point'),'coordinates',f'{x:.6f},{y:.6f},0')
def icon_bytes():
    # Solid transparent-background white dot: offline tintable KML marker.
    def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
    raw=b''.join(b'\x00'+bytes(q for x in range(16) for q in (255,255,255,255 if (x-7.5)**2+(y-7.5)**2<=49 else 0)) for y in range(16))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',16,16,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
def save_kmz(name,tree,folder=ROOT):
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:path=f.name
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('doc.kml',xml(tree));z.writestr('dot.png',icon_bytes())
    os.replace(path,folder/name)
def colors():
    return ['ff803a16','ffb46430','ffdcb572','fff5e7c2','fff7f7f7','ff99d6ff','ff4c9aff','ff3966eb','ff3033c0']
from datetime import datetime
def register(d):
    for i,c in enumerate(colors()):
        style(d,'c'+str(i),c,.65)
        line=sub(d,'Style',id='l'+str(i));l=sub(line,'LineStyle');sub(l,'color',c);sub(l,'width',2.1)
def binval(v,hi,lo=0):return max(0,min(8,int((v-lo)/(hi-lo)*8.9999)))
def coordinate(p):
    x,y=map(float,p)
    if not -180<=x<=180 or not -90<=y<=90 or not math.isfinite(x+y):raise ValueError('Invalid export coordinate')
    return f'{x:.6f},{y:.6f},0'
def line(d,name,pts,desc,sty,when=None,span=None):
    pm=sub(d,'Placemark');sub(pm,'name',name);sub(pm,'description',desc);sub(pm,'styleUrl','#'+sty)
    if when:sub(sub(pm,'TimeStamp'),'when',when)
    elif span:
        t=sub(pm,'TimeSpan');sub(t,'begin',span[0]);sub(t,'end',span[1])
    q=sub(pm,'LineString');sub(q,'tessellate','1');sub(q,'coordinates',' '.join(coordinate(p) for p in pts))
def folder(d,title,description,visible=False):
 f=sub(d,'Folder');sub(f,'name',title);sub(f,'description',description);sub(f,'visibility',int(visible));return f
def geographic_boundary(d,geom,region):
 if geom.geom_type=='Polygon':
  line(d,region,list(geom.exterior.coords),'geoBoundaries DataMeet CC BY 2.5 IN; simplified reference, not legal delineation.','boundary')
 elif hasattr(geom,'geoms'):
  for g in geom.geoms:geographic_boundary(d,g,region)
def make_region(region,snapshots,out=ROOT):
 k,d=doc(region+' · COASTAL-V1.0S','Scientific model/analysis samples, independent valid times. Weather and waves 0.25° native; KMZ thinned 0.5°. SST daily analysis, sparse model currents. Not gauges or official warnings. Boundaries geoBoundaries gbOpen / DataMeet CC BY 2.5 IN. Study windows approximate.')
 register(d)
 st=sub(d,'Style',id='boundary');l=sub(st,'LineStyle');sub(l,'color','ffd9d9d9');sub(l,'width',2.3);style(d,'site','ff22ccff',1)
 b=folder(d,'Administrative reference outline','Source: geoBoundaries gbOpen IND ADM1, DataMeet India community, CC BY 2.5 IN, 2011 reference; display only.',True)
 geographic_boundary(b,a.geography()[region],region)
 f=folder(d,'Coastal reference locations','Approximate named locations, not station network.',True)
 for name,y,x in r.sites(region):point(f,name,x,y,'Reference location (not an instrument).','site')
 for key in ('wind','t2m','mslp','rain','hs','sst','anom','current'):
  label,unit,_,lo,hi,ds=a.FIELDS[key];o=snapshots[ds]
  frames=([24,48] if key=='rain' else list(p.LEADS)) if ds in ('atmos','wave') else sorted(o['frames']) if ds=='currents' else [None]
  for frame in frames:
   lead=24 if ds in ('sst','currents') else frame;ct=frame if ds=='currents' else None
   y,x,z,uv,valid=a.field(o,key,region,lead,ct)
   when=valid
   name=f'{label} · {valid}' + (f' · f{lead:03}' if ds in ('atmos','wave') else '')
   description=f'{o["citation"]} | {o["definition"]} | units {unit} | valid {valid}'
   f=folder(d,name,description,key=='wind' and lead==24)
   if key=='current':samples=a.sample_table(o,key,region,lead,ct)
   else:
    # Every other native row/column; use actual grid locations.
    import pandas as pd
    xx,yy=np.meshgrid(x[::2],y[::2]);q={'latitude':yy.ravel(),'longitude':xx.ravel(),'value':z[::2,::2].ravel()}
    if uv:q.update(east_m_s=uv[0][::2,::2].ravel(),north_m_s=uv[1][::2,::2].ravel())
    samples=pd.DataFrame(q).dropna(subset=['value'])
   for row in samples.itertuples():
    v=float(row.value);xx,yy=float(row.longitude),float(row.latitude);idx=binval(v,hi,lo)
    desc=f'{label}={v:.3f} {unit}; valid {valid}; init {o.get("init_utc","not supplied")}. Provider model or gridded analysis, not station observation.'
    if uv:
     u,w=row.east_m_s,row.north_m_s;scale=.025 if key=='wind' else .26;dx=u*scale/max(.3,math.cos(math.radians(yy)));dy=w*scale;ex,ey=xx+dx,yy+dy
     head=math.hypot(dx,dy)*.3;angle=math.atan2(dy,dx)
     pts=[(xx,yy),(ex,ey),(ex-head*math.cos(angle-.6),ey-head*math.sin(angle-.6)),(ex,ey),(ex-head*math.cos(angle+.6),ey-head*math.sin(angle+.6))]
     line(f,f'{v:.2f} {unit}',pts,desc+f' East {u:.3f}, north {w:.3f} m/s. Display-scaled arrow.','l'+str(idx),when)
    else:point(f,f'{v:.2f} {unit}',xx,yy,desc,'c'+str(idx),when)
 o=snapshots['cyclones'];f=folder(d,'IBTrACS archived storm track points (2022 onward)',o['citation']+'; geographic subset, no detection or predicted tracks.')
 d0=a.tracks(o,region,2022,2100)
 for row in d0.itertuples():point(f,f'{row.name} / {row.sid}',row.longitude,row.latitude,f'{row.utc}; track type {row.track_type}; archive record, not a warning.','c4',row.utc)
 name=r.slug(region)+'.kmz';save_kmz(name,k,out)
 return name,region,len(d.findall('.//'+tag('Placemark')))
def generate(out=ROOT):
 snapshots={k:p.load(k)[0] for k in ('atmos','wave','sst','currents','cyclones')}
 entries=[make_region(region,snapshots,out) for region in list(r.REGIONS)+[r.ALL]]
 for fn,remote in [('local_index.kml',False),('live_network.kml',True)]:
  k,d=doc('Indian coastal states and islands · COASTAL-V1.0S','Select region layer. Forecast, analysis, archive and model times are independent. Not official advisories.')
  for name,title,_ in entries:
   n=sub(d,'NetworkLink');sub(n,'name',title);sub(n,'visibility',0);link=sub(n,'Link');sub(link,'href',(BASE if remote else '')+name)
   if remote:sub(link,'refreshMode','onInterval');sub(link,'refreshInterval',3600)
  (out/fn).write_bytes(xml(k))
 return entries

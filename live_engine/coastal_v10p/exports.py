"""KML/KMZ snapshots: geographic sample cells or explicitly nonlocal summary pins."""
import math,zipfile,os,tempfile,struct,zlib
from xml.etree import ElementTree as E
import numpy as np
from . import providers as p,analysis as a
ROOT=p.ROOT/'google_earth/coastal_v10p'
NS='http://www.opengis.net/kml/2.2';E.register_namespace('',NS)
BASE='https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10p/'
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
def render_grid(o,hem,key,folder):
    field={'ice_fraction':('concentration','Sea ice concentration (%)',0,100),'sst_c':('sst','SST (°C)',-2,16),'anomaly_c':('anomaly','SST anomaly (°C)',-5,5)}[key]
    name=f'{hem.lower()}_{field[0]}.kmz';title=f'{hem} {field[1]}'
    k,d=doc(title,o['citation']+' | '+o['valid_through']+' UTC | 1 degree sampled grid, blank/masked cells not zero.')
    palette=colors()
    if key=='ice_fraction':palette=['ffd8dfeb','ffd7c1a0','ffdcab7b','ffe3ad83','ffe7c8a5','fff0dec4','fff6eedd','fffcf7f0','ffffffff']
    for i,c in enumerate(palette):style(d,'c'+str(i),c)
    pts=a.points(o,hem,key)
    for y,x,v in pts[['latitude','longitude',key]].itertuples(index=False,name=None):
        bin=max(0,min(8,int((v-field[2])/(field[3]-field[2])*9)))
        point(d,f'{v:.2f}',x,y,f'{title}: {v:.3f}; {o["valid_through"]} UTC; sampled OISST grid cell. {o["source_status"]}.','c'+str(bin),o['valid_through'])
    save_kmz(name,k,folder);return name,title,len(pts)
def render_glaciers(o,folder):
    name='glacier_mass_change.kmz';title='WGMS glacier mass change'
    k,d=doc(title,f'{o["citation"]}; hydrological end year {o["grid_year"]}; native 0.5° grid; Gt and m water equivalent, modeled annual estimates.')
    for i,c in enumerate(colors()[::-1]):style(d,'c'+str(i),c)
    for y,x,mwe,gt,ms,gs,area in o['grid']:
        bin=max(0,min(8,int((mwe+3)/6*9)))
        point(d,f'{mwe:+.3f} m w.e.',x,y,f'Hydrological end year {o["grid_year"]}; {mwe:+.3f} ± {ms:.3f} m w.e.; {gt:+.4f} ± {gs:.4f} Gt; glacier area {area:.3f} km². 1-sigma provider uncertainty.','c'+str(bin))
    save_kmz(name,k,folder);return name,title,len(o['grid'])
def summary(name,title,description,x,y,folder,when=None):
    k,d=doc(title,description+' | Pin is a geographic reference for a regional aggregate, NOT a point reading.')
    style(d,'summary','ffdd8e19',1.1);point(d,title,x,y,description+' Geographic reference marker only.','summary',when)
    save_kmz(name,k,folder);return name,title,1
def generate(folder=ROOT):
    days=p.polar_dates();o,_=p.load(p.polar_key(days[-1]));entries=[]
    for h in p.EXT:
        for key in ('ice_fraction','sst_c','anomaly_c'):entries.append(render_grid(o,h,key,folder))
    e,_=p.load('extent')
    for h,y in [('Arctic',85),('Antarctic',-85)]:
        day,v,missing=e['rows'][h][-1];entries.append(summary(h.lower()+'_extent.kmz',h+' sea ice extent summary',f'{e["citation"]}. Valid {day}; extent {v:.3f} million km²; missing area {missing:.3f} million km².',0,y,folder,day))
    t,_=p.load('piomas');day,v=t['series']['thickness'][-1];vd,vv=t['series']['volume'][-1]
    entries.append(summary('piomas_arctic.kmz','PIOMAS Arctic thickness and volume',f'{t["citation"]}; modeled regional mean {v:.3f} m on {day}; volume {vv:.3f} thousand km³ on {vd}. {t["definition"]}',30,83,folder,day))
    o,_=p.load('age');year,*vals=o['rows'][-1];values='; '.join(f'{k}: {v*2.589988110336/1e6:.4f} million km²' for k,v in zip(o['classes'],vals))
    entries.append(summary('arctic_age_archive.kmz','Historical Arctic ice age distribution',f'{o["citation"]}; {year} minimum September week: {values}; not current weekly age grid.',-40,83,folder,str(year)))
    o,_=p.load('glaciers');entries.append(render_glaciers(o,folder))
    o,_=p.load('sheets')
    for h,x,y,v,unc in [('Greenland',-42,72,o['rows'][-1][1],o['rows'][-1][2]),('Antarctica',0,-82,o['rows'][-1][3],o['rows'][-1][4])]:
        name='greenland_ice_sheet.kmz' if h=='Greenland' else 'antarctica_ice_sheet.kmz'
        entries.append(summary(name,h+' ice mass anomaly',f'{o["citation"]}. Historical September 2022 mass relative to April 2002: {v:+.2f} ± {unc:.2f} Gt. Not current.',x,y,folder,'2022-09'))
    for filename,remote in [('local_index.kml',False),('live_network.kml',True)]:
        k,d=doc('COASTAL-V1.0P Polar Climate','Dated independent scientific snapshots; remote links require public publication.')
        for name,title,n in entries:
            l=sub(d,'NetworkLink');sub(l,'name',title);sub(l,'visibility',0);link=sub(l,'Link');sub(link,'href',(BASE if remote else '')+name)
            if remote:sub(link,'refreshMode','onInterval');sub(link,'refreshInterval',3600)
        (folder/filename).write_bytes(xml(k))
    return entries

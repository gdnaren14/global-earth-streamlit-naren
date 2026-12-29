"""KML/KMZ snapshots: geographic sample cells or explicitly nonlocal summary pins."""
import math,zipfile,os,tempfile,struct,zlib
from xml.etree import ElementTree as E
import numpy as np
from . import providers as p,analysis as a
ROOT=p.ROOT/'google_earth/coastal_v10q'
NS='http://www.opengis.net/kml/2.2';E.register_namespace('',NS)
BASE='https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10q/'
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
def field_layer(name,title,o,d,key,folder,when=None,extra=''):
    k,docu=doc(title,f"{o['citation']} | {o['definition']} | Coverage {o['valid_through']} | {extra}")
    label,cmap,lo,hi=a.FIELDS[key]
    palette=colors()
    if key in ('swe','depth','presence','permafrost','category','duration','uncertainty','area_km2'):palette=['ffd9e8f4','ffcecfb2','ffb9b08b','ff9ba077','ff819462','ff697b49','ff4e6740','ff3b4932','ff302a25']
    if key=='mwe':palette=palette[::-1]
    for i,c in enumerate(palette):style(docu,'c'+str(i),c)
    for row in d[['latitude','longitude',key]].itertuples(index=False,name=None):
        y,x,v=row
        if not math.isfinite(v):continue
        b=max(0,min(8,int((v-lo)/(hi-lo)*8.9999)))
        point(docu,f'{v:.3f}',x,y,f'{label}: {v:.4f}. Provider coverage {o["valid_through"]}. {extra}','c'+str(b),when)
    save_kmz(name,k,folder);return name,title,len(docu.findall(tag('Placemark')))
def generate(folder=ROOT):
    entries=[];o,_=p.load(p.daykey(p.ocean_dates()[-1]));day=o['valid_through']
    for r in p.OCEANS:
        for field in ('sst','anomaly','category','duration','uncertainty'):
            name=r.lower().replace(' ','_')+'_'+field+'.kmz';d=a.ocean_frame(o,r,field)
            entries.append(field_layer(name,r+' — '+a.FIELDS[field][0],o,d,field,folder,day,'Dated sampled provider grid.'))
    ds=p.gfs_dates();s,_=p.load(p.gfs_key(ds[-1]))
    for field in ('presence','swe','depth'):
        d=a.points(a.gfs_grid(s,field),field);d=d[d[field]>0]
        entries.append(field_layer('gfs_'+field+'.kmz','GFS '+a.FIELDS[field][0],s,d,field,folder,s['valid_through'],'Only positive model samples (presence threshold 1 mm); absence of icon not proof of snow-free terrain.'))
    if len(ds)>1:
        early,_=p.load(p.gfs_key(ds[-2]));d=a.points(a.snow_decline(early,s),'decline');d=a.subset(d,p.MOUNTAINS['High Mountain Asia window']);d=d[d.decline>0]
        if len(d):entries.append(field_layer('gfs_swe_decline.kmz','GFS positive SWE decline',s,d,'decline',folder,s['valid_through'],f'{ds[-2]} to {ds[-1]}. Positive only; not measured melt or river runoff.'))
    pf,_=p.load('permafrost')
    for label,name in [('Historical mean','permafrost_historical.kmz'),('+2°C stabilized warming mean','permafrost_warming.kmz')]:
        d=a.points(dict(lat=pf['lat'],lon=pf['lon'],fields={'permafrost':pf['fields'][label]}),'permafrost');d=d[d.permafrost>0]
        entries.append(field_layer(name,'Permafrost — '+label,pf,d,'permafrost',folder,None,'Positive fraction only; no calendar forecast.'))
    g,_=p.load('glaciers')
    for r,short in zip(p.MOUNTAINS,('himalaya','karakoram','tibet','indian_himalaya','hma')):
        d=a.glacier_points(g,g['years'][-1],r)
        entries.append(field_layer('glaciers_'+short+'.kmz','WGMS — '+r,g,d,'mwe',folder,None,'Hydrological end year; modeled cell estimate.'))
    l,_=p.load('lakes');d=a.lake_frame(l);d=d[d.area_km2>=.1]
    entries.append(field_layer('glacial_lakes.kmz','High Mountain Asia lake inventory (area ≥0.1 km²)',l,d,'area_km2',folder,None,'Filtered lake points. Full inventory available in Streamlit.'))
    l,_=p.load('glo');d=a.lake_frame(l);d=d[np.isfinite(d.expansion_km2_y)&np.isfinite(d.latitude)&np.isfinite(d.longitude)]
    entries.append(field_layer('glo_expansion.kmz','GLO historical lake area change',l,d,'expansion_km2_y',folder,None,'Independent Sentinel-2 area trend; not an outburst hazard classification.'))
    for filename,remote in [('local_index.kml',False),('live_network.kml',True)]:
        k,d=doc('COASTAL-V1.0Q Mountain and Ocean','Dated scientific snapshots; remote requires public repository publication. Each layer documents its source.')
        for name,title,n in entries:
            l=sub(d,'NetworkLink');sub(l,'name',title);sub(l,'visibility',0);link=sub(l,'Link');sub(link,'href',(BASE if remote else '')+name)
            if remote:sub(link,'refreshMode','onInterval');sub(link,'refreshInterval',3600)
        (folder/filename).write_bytes(xml(k))
    return entries

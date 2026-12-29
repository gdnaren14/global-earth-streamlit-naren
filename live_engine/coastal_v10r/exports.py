"""KML/KMZ snapshots: geographic sample cells or explicitly nonlocal summary pins."""
import math,zipfile,os,tempfile,struct,zlib
from xml.etree import ElementTree as E
import numpy as np
from . import providers as p,analysis as a
ROOT=p.ROOT/'google_earth/coastal_v10r'
NS='http://www.opengis.net/kml/2.2';E.register_namespace('',NS)
BASE='https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10r/'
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
def arrows(name,title,o,y,x,f,folder,when=None,current=False):
    k,d=doc(title,f"{o['citation']} | {o['definition']} | sampled arrows visually scaled, not actual trajectories | valid {when or 'climatology'}");register(d)
    stride=1 if current or o['dataset']=='monsoon' else 3
    for i in range(0,len(y),stride):
        for j in range(0,len(x),stride):
            u,v=f['u'][i,j],f['v'][i,j];speed=math.hypot(u,v)
            if not math.isfinite(speed) or speed<.001:continue
            scale=.7 if current else .025;xx=float(x[j]);yy=float(y[i]);vx=u*scale/max(.3,math.cos(math.radians(yy)));vy=v*scale
            ex,ey=xx+vx,yy+vy;head=math.hypot(vx,vy)*.28;angle=math.atan2(vy,vx)
            left=(ex-head*math.cos(angle-.5),ey-head*math.sin(angle-.5));right=(ex-head*math.cos(angle+.5),ey-head*math.sin(angle+.5))
            line(d,f'{speed:.2f} m/s',[(xx,yy),(ex,ey),left,(ex,ey),right],f'East {u:.3f} m/s; north {v:.3f} m/s; speed {speed:.3f}; display-scaled arrow.',f'l{binval(speed,1.5 if current else 25)}',when)
    save_kmz(name,k,folder);return name,title,len(d.findall(tag('Placemark')))
def scalar(name,title,o,y,x,v,hi,folder,when,unit,lo=0):
    k,d=doc(title,f"{o['citation']} | {o['definition']} | sample every 1° (native 0.25°); plotted field valid {when}");register(d)
    for i in range(0,len(y),2):
        for j in range(0,len(x),2):
            z=v[i,j]
            if not math.isfinite(z):continue
            point(d,f'{z:.2f} {unit}',x[j],y[i],f'{title}: {z:.3f} {unit}; valid {when}',f'c{binval(z,hi,lo)}',when)
    save_kmz(name,k,folder);return name,title,len(d.findall(tag('Placemark')))
def cyclone(name,title,o,region,folder):
    import pandas as pd
    d0=a.tracks(o,region,2022,2100);k,d=doc(title,f"{o['citation']} | {o['definition']} | 2022 onward only. Blue archive/red provisional; current warning link https://rsmcnewdelhi.imd.gov.in/")
    for key,color in [('archive','ffdf781f'),('provisional','ff5555d2')]:
        style(d,key+'p',color,.7);q=sub(d,'Style',id=key);l=sub(q,'LineStyle');sub(l,'color',color);sub(l,'width',2.4)
    for sid,g in d0.groupby('sid'):
        g=g.sort_values('utc');parts=(pd.to_datetime(g.utc).diff().dt.total_seconds().fillna(0)>43200).cumsum()
        for _,part in g.groupby(parts):
            pts=list(zip(part.longitude,part.latitude));label=f'{part.iloc[0]["name"]} ({sid})';t=part.utc.tolist();sty='provisional' if 'PROVISIONAL' in part.track_type.values else 'archive'
            if len(pts)>1:line(d,label,pts,'IBTrACS archive points, not predicted path. '+sty,sty,span=(t[0],t[-1]))
            else:point(d,label,*pts[0],'IBTrACS archive point, not active warning.',sty+'p',t[0])
    save_kmz(name,k,folder);return name,title,len(d.findall(tag('Placemark')))
def generate(folder=ROOT):
    at,_=p.load('atmos');wa,_=p.load('wave');cu,_=p.load('currents');cy,_=p.load('cyclones');mo,_=p.load('monsoon');entries=[]
    for region in ('Indian Ocean','Arabian Sea','Bay of Bengal'):
        slug=region.lower().replace(' ','_')
        for lead in p.LEADS:
            y,x,f=a.vector(at,lead,region);entries.append(arrows(f'{slug}_wind_f{lead:03}.kmz',f'{region} 10 m wind f{lead:03}',at,y,x,f,folder,at['frames'][str(lead)]['valid']))
    for region in ('Indian Ocean','Arabian Sea'):
        slug=region.lower().replace(' ','_')
        for lead in p.LEADS:
            y,x,f=a.field(wa,lead,region,'hs');entries.append(scalar(f'{slug}_wave_f{lead:03}.kmz',f'{region} significant wave height f{lead:03}',wa,y,x,f['hs'],10,folder,wa['frames'][str(lead)]['valid'],'m'))
        for key,hi,unit in [('swell',8,'m'),('period',20,'s')]:
            y,x,f=a.field(wa,0,region,key);entries.append(scalar(f'{slug}_{key}_f000.kmz',f'{region} {key} f000',wa,y,x,f[key],hi,folder,wa['frames']['0']['valid'],unit))
    for region in ('Indian Ocean','Bay of Bengal'):
        slug=region.lower().replace(' ','_')
        for interval,lead,ending in [('0–24h',24,'f024'),('24–48h',48,'day2'),('0–48h',48,'f048')]:
            y,x,f=a.rain(at,interval,region);entries.append(scalar(f'{slug}_precip_{ending}.kmz',f'{region} precipitation {interval} from {at["init_utc"]}',at,y,x,f['rain'],120,folder,at['frames'][str(lead)]['valid'],'mm'))
    for region in ('Arabian Sea','Bay of Bengal'):
        slug=region.lower().replace(' ','_');y,x,f=a.field(at,0,region,'mslp');entries.append(scalar(f'{slug}_pressure.kmz',f'{region} mean sea-level pressure f000',at,y,x,f['mslp'],1030,folder,at['frames']['0']['valid'],'hPa',980))
        entries.append(cyclone(slug+'_cyclones.kmz',region+' IBTrACS 2022 onward',cy,region,folder))
    ts=sorted(cu['frames'])[0];y,x,f=a.vector(cu,ts,'Indian Ocean');entries.append(arrows('indian_ocean_currents.kmz','Indian Ocean merged surface currents',cu,y,x,f,folder,ts,True))
    for season,short in [('Southwest (JJAS)','southwest'),('Northeast (OND)','northeast')]:
        y,x,f=a.seasonal(mo,season);entries.append(arrows(f'monsoon_{short}.kmz',season+' 850 hPa 1991–2020 mean',mo,y,x,f,folder))
    for filename,remote in [('local_index.kml',False),('live_network.kml',True)]:
        k,d=doc('COASTAL-V1.0R Indian Ocean','Select individual model layers; independent issue/valid times, historical and provisional tracks, no warnings.')
        for name,title,count in entries:
            l=sub(d,'NetworkLink');sub(l,'name',title);sub(l,'visibility',0);link=sub(l,'Link');sub(link,'href',(BASE if remote else '')+name)
            if remote:sub(link,'refreshMode','onInterval');sub(link,'refreshInterval',3600)
        (folder/filename).write_bytes(xml(k))
    return entries

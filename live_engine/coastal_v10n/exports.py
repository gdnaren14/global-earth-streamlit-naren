"""Google Earth KML/KMZ geographic layers; observations, stats and climatology separate."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
import math,os,tempfile,html,json
from . import providers as p
NS='http://www.opengis.net/kml/2.2';ET.register_namespace('',NS)
OUT=p.ROOT/'google_earth/coastal_v10n'
COLORS=['ff905220','ffb66a28','ffd68e32','ffcad94c','ff70dc7a','ff29c5c4','ff2478f2','ff2526d8']
def sub(parent,k,t=None,**kw):
    a=ET.SubElement(parent,'{'+NS+'}'+k,kw)
    if t is not None:a.text=str(t)
    return a
def doc(name,descr):
    r=ET.Element('{'+NS+'}kml');d=sub(r,'Document');sub(d,'name',name);sub(d,'description',descr);return r,d
def output(path,root,kmz=False,extras=None):
    path.parent.mkdir(parents=True,exist_ok=True);b=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:tmp=Path(f.name)
    try:
        if kmz:
            with ZipFile(tmp,'w',ZIP_DEFLATED) as z:
                z.writestr('doc.kml',b)
                for n,v in (extras or {}).items():z.writestr(n,v)
        else:tmp.write_bytes(b)
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()
def export_points(filename,title,rows,unit,details,stamp=None,log=False,range_=None):
    r,d=doc(title,details);rows=[q for q in rows if q.get('lat') is not None and q.get('lon') is not None and q.get('value') is not None and math.isfinite(q['value'])]
    if not rows:raise ValueError('No valid export data')
    v=lambda x:math.log1p(max(0,x)) if log else x
    a,b=range_ or (min(q['value'] for q in rows),max(q['value'] for q in rows));a,b=v(a),v(b)
    for i,c in enumerate(COLORS):
        s=sub(d,'Style',id='c'+str(i));is_=sub(s,'IconStyle');sub(is_,'color',c);sub(is_,'scale',.45);ls=sub(s,'LabelStyle');sub(ls,'scale',0)
    for q in rows:
        y,x=p.xy(q['lat'],q['lon']);z=q['value'];i=max(0,min(len(COLORS)-1,int((v(z)-a)/max(b-a,1e-12)*len(COLORS))))
        m=sub(d,'Placemark');sub(m,'name',q.get('name',f'{z:,.3g} {unit}'));sub(m,'description',f"{z:,.5g} {unit} | "+details);sub(m,'styleUrl','#c'+str(i))
        if stamp:ts=sub(m,'TimeStamp');sub(ts,'when',stamp)
        pt=sub(m,'Point');sub(pt,'altitudeMode','clampToGround');sub(pt,'coordinates',f'{x:.7f},{y:.7f},0')
    output(OUT/filename,r,True);return filename,len(rows)
from . import analysis as a
FILES=tuple(k+'.kmz' for k in a.NAMES)+('arabian_oxygen.kmz','station_ph.kmz','station_pco2.kmz','station_delta_pco2.kmz')
def desc(o):
    return o['kind']+' | '+o['period']+' | '+o['citation']+' | '+o['sources'][0]['url']
def grid_export(k,depth,region,filename):
    o,_=p.load(k);d=a.points(o,depth,region)
    lo,hi,_=a.SCALES[k]
    label=f'{a.NAMES[k]} · {depth} m · {region}'
    details=desc(o)+' | '+o['resolution']+f' | Sampled cell centers, not continuous measurements. Color scale {lo} to {hi} {o["unit"]}, clipped outside.'
    return export_points(filename,label,d.to_dict('records'),o['unit'],details,range_=(lo,hi))
def station_export(d,field,title,unit,filename,o,range_):
    r,doc_=doc(title,desc(o)+' | Each placemark records last valid individual timestamp; not a synchronized global field.')
    lo,hi=range_
    for i,c in enumerate(COLORS):
        s=sub(doc_,'Style',id='s'+str(i));is_=sub(s,'IconStyle');sub(is_,'color',c);sub(is_,'scale',.8)
    q=a.last_stations(d,field)
    for row in q.to_dict('records'):
        y,x=p.xy(row['latitude'],row['longitude']);val=float(row[field])
        if not math.isfinite(val):continue
        i=max(0,min(len(COLORS)-1,int((val-lo)/(hi-lo)*len(COLORS))))
        m=sub(doc_,'Placemark');sub(m,'name',f'{row["station_id"]} · {val:.3g} {unit}');sub(m,'styleUrl','#s'+str(i));stamp=row['time'].strftime('%Y-%m-%dT%H:%M:%SZ')
        sub(m,'description',f'{stamp} | {val:.6g} {unit} | '+desc(o))
        ts=sub(m,'TimeStamp');sub(ts,'when',stamp)
        pt=sub(m,'Point');sub(pt,'coordinates',f'{x:.7f},{y:.7f},0')
    output(OUT/filename,r,True)
    return filename,len(q)
def network(remote=False):
    r,d=doc('COASTAL-V1.0N · '+('Published network links' if remote else 'Local layer index'),'Historical climatologies and last valid station observations. Network links refresh published files only, not the provider itself.')
    for name in FILES:
        n=sub(d,'NetworkLink');sub(n,'name',name[:-4].replace('_',' ').title());sub(n,'visibility',0);link=sub(n,'Link')
        url=('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10n/' if remote else '')+name
        sub(link,'href',url)
        if remote:sub(link,'refreshMode','onInterval');sub(link,'refreshInterval',3600)
    output(OUT/('live_network.kml' if remote else 'local_index.kml'),r)
def generate():
    results=[]
    for k in a.NAMES:
        results.append(grid_export(k,0,'Global',k+'.kmz'))
    results.append(grid_export('oxygen',200,'Arabian','arabian_oxygen.kmz'))
    o,_=p.load('mooring');d=a.moor_df(o)
    results.append(station_export(d,'pH_sw','Last reported station seawater pH','pH','station_ph.kmz',o,(7.6,8.4)))
    results.append(station_export(d,'pCO2_sw','Last reported station seawater pCO₂','µatm','station_pco2.kmz',o,(200,800)))
    results.append(station_export(a.exchange(d,1,1),'delta_uatm','Last paired seawater minus air pCO₂','µatm','station_delta_pco2.kmz',o,(-200,200)))
    network();network(True)
    return results

"""Google Earth KML/KMZ geographic layers; observations, stats and climatology separate."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
import math,os,tempfile,html
from . import providers as p
NS='http://www.opengis.net/kml/2.2';ET.register_namespace('',NS)
OUT=p.ROOT/'google_earth/coastal_v10l'
COLORS=['ff905220','ffb66a28','ffd68e32','ffcad94c','ff70dc7a','ff29c5c4','ff2478f2','ff2526d8']
def sub(parent,k,t=None,**kw):
    a=ET.SubElement(parent,'{'+NS+'}'+k,kw)
    if t is not None:a.text=str(t)
    return a
def doc(name,descr):
    r=ET.Element('{'+NS+'}kml');d=sub(r,'Document');sub(d,'name',name);sub(d,'description',descr);return r,d
def output(path,root,kmz=False):
    path.parent.mkdir(parents=True,exist_ok=True);b=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:tmp=Path(f.name)
    try:
        if kmz:
            with ZipFile(tmp,'w',ZIP_DEFLATED) as z:z.writestr('doc.kml',b)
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
def desc(o):
    return o['kind']+' | Source period: '+o['valid_through']+' | Sources: '+', '.join(s['url'] for s in o['sources'])
def generate():
    out=[]
    for k,name in [('capture','global_capture_countries'),('aquaculture','global_aquaculture_countries')]:
        o,_=p.load(k);y=int(o['valid_through']);rows=[dict(**r,**o['countries'][r['code']],name=o['countries'][r['code']]['country']) for r in o['rows'] if r['year']==y and r['code']!='WLD']
        out.append(export_points(name+'.kmz',name.replace('_',' ').title(),rows,o['unit'],desc(o)+' | Capital reference points, not fish/farm locations.',log=True))
    o,_=p.load('cmfri');rows=[dict(**r,name=r['state']) for r in o['rows'] if r['year']==int(o['valid_through'])]
    out.append(export_points('india_marine_landings.kmz','CMFRI mainland marine landings',rows,o['unit'],desc(o)+' | Illustrative coastal anchors, not survey locations.',log=True))
    o,_=p.load('sst')
    for reg,z in o['regions'].items():out.append(export_points(reg+'_sst.kmz',reg.title()+' sea surface temperature',z['rows'],o['unit'],desc(o),o['valid_through'],range_=(-2,33)))
    for reg in ('global','karnataka'):
        o,_=p.load('chl_'+reg);out.append(export_points(reg+'_chlorophyll.kmz',reg.title()+' chlorophyll-a',o['rows'],o['unit'],desc(o),o['valid_through'],log=True))
    o,_=p.load('oxygen')
    for reg,dep,suf in [('global',0,'surface'),('karnataka',0,'surface'),('karnataka',200,'200m')]:
        out.append(export_points(reg+'_oxygen_'+suf+'.kmz',reg.title()+' oxygen climatology '+str(dep)+' m',o['layers'][f'{reg}_{dep}']['rows'],o['unit'],desc(o)+' | Depth: '+str(dep)+' m; not live.',range_=(0,350)))
    for live in (False,True):
        r,d=doc('COASTAL-V1.0L Fisheries research layers','Dated snapshots and historical statistics, not fish-location forecasts.')
        for f,c in out:
            nl=sub(d,'NetworkLink');sub(nl,'name',f.replace('_',' ').replace('.kmz',''));sub(nl,'visibility',0);l=sub(nl,'Link');sub(l,'href',('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10l/' if live else '')+f)
            if live:sub(l,'refreshMode','onInterval');sub(l,'refreshInterval',3600)
        output(OUT/('live_network.kml' if live else 'local_index.kml'),r)
    return out
if __name__=='__main__':
    for x in generate():print(*x)

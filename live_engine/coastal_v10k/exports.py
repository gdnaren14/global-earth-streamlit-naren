"""KML exports with explicit observation/model provenance; no false event markers."""
import io,zipfile,math,html
from xml.etree import ElementTree as ET
from .providers import point
K='http://www.opengis.net/kml/2.2';ET.register_namespace('',K)
BASE='https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10k/'
def n(a,k,t=None):
    x=ET.SubElement(a,'{'+K+'}'+k)
    if t is not None:x.text=str(t)
    return x
def doc(name,desc):
    r=ET.Element('{'+K+'}kml');d=n(r,'Document');n(d,'name',name);n(d,'description',html.escape(desc));return r,d
def wrap(root):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        i=zipfile.ZipInfo('doc.kml',(2020,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,ET.tostring(root,encoding='utf-8',xml_declaration=True))
    return b.getvalue()
def description(p,r,desc):
    txt=desc+'\n'+'\n'.join(f'{k}: {v}' for k,v in r.items() if k not in ('geometry','lat','lon') and v is not None)
    n(p,'description',html.escape(txt))
def marker_style(p,c):
    s=n(p,'Style');i=n(s,'IconStyle');n(i,'color',c);n(i,'scale','0.55');n(n(s,'LabelStyle'),'scale','0')
def points(name,desc,rows,field=None,unit=''):
    root,d=doc(name,desc);rows=list(rows)
    ok=[float(r[field]) for r in rows if field and isinstance(r.get(field),(int,float)) and math.isfinite(float(r[field])) and float(r[field])>=0]
    lo,hi=(min(ok),max(ok)) if ok else (0,0)
    for r in rows:
        lat,lon=point(r['lat'],r['lon']);p=n(d,'Placemark');v=r.get(field) if field else None
        title=str(r.get('name',r.get('id','Sample')))
        if isinstance(v,(int,float)) and math.isfinite(v):title+=f' | {v:.4g} {unit}'
        n(p,'name',title);description(p,r,desc);f=.5
        if isinstance(v,(int,float)) and math.isfinite(v) and hi>lo and lo>=0:f=(math.log1p(v)-math.log1p(lo))/(math.log1p(hi)-math.log1p(lo))
        c=f'ff{int(195-140*f):02x}{int(175-100*f):02x}{int(35+215*f):02x}'
        marker_style(p,c);n(n(p,'Point'),'coordinates',f'{lon},{lat},0')
    if not rows:raise ValueError('No geographic records')
    return wrap(root)
def polygon(parent,rings):
    p=n(parent,'Polygon');n(p,'tessellate','1')
    for i,ring in enumerate(rings):
        b=n(n(p,'outerBoundaryIs' if i==0 else 'innerBoundaryIs'),'LinearRing')
        if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError('Invalid ring')
        pts=[]
        for x,y in ring:
            y,x=point(y,x);pts.append(f'{x},{y},0')
        n(b,'coordinates',' '.join(pts))
def scenes(rows):
    desc='Copernicus Sentinel-1 GRD catalogue scene FOOTPRINTS ONLY; no pixel inspection or oil detection. Contains modified Copernicus catalogue information.'
    root,d=doc('Sentinel-1 GRD scene catalogue',desc)
    for r in rows:
        p=n(d,'Placemark');n(p,'name',r['name']);description(p,r,desc)
        s=n(p,'Style');n(n(s,'LineStyle'),'color','ffdf7a2e');n(n(s,'PolyStyle'),'color','30df7a2e')
        g=r['geometry'];pp=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        holder=n(p,'MultiGeometry') if len(pp)>1 else p
        for rs in pp:polygon(holder,rs)
    return wrap(root)
def drift_path(rows):
    desc='HYPOTHETICAL constant-current and windage tracer trajectory. Not an actual oil spill, observed slick, operational forecast, or beaching estimate.'
    root,d=doc('Hypothetical oil-drift research scenario',desc)
    p=n(d,'Placemark');n(p,'name','Hypothetical path');n(p,'description',html.escape(desc))
    style=n(p,'Style');line=n(style,'LineStyle');n(line,'color','ff2e72e3');n(line,'width','3')
    g=n(p,'MultiGeometry');segments=[[]];prev=None
    for r in rows:
        y,x=point(r['lat'],r['lon'])
        if prev is not None and abs(x-prev)>180:segments.append([])
        segments[-1].append(f'{x},{y},0');prev=x
        m=n(d,'Placemark');n(m,'name',f"Hypothetical T+{r['hour']}h");description(m,r,desc);marker_style(m,'ff2e72e3');n(n(m,'Point'),'coordinates',f'{x},{y},0')
    for s in segments:
        if len(s)>=2:n(n(g,'LineString'),'coordinates',' '.join(s))
    if not len(g):p.remove(g);d.remove(p)
    return wrap(root)
def atlas(path,names,network=False):
    root,d=doc('COASTAL-V1.0K Marine pollution research','Dated monitoring archives, model estimates and catalogue coverage. Not current pollution alerts.')
    for f in sorted(names):
        nl=n(d,'NetworkLink');n(nl,'name',f.removesuffix('.kmz').replace('_',' '));lk=n(nl,'Link');n(lk,'href',(BASE if network else '')+f)
        if network:n(lk,'refreshMode','onInterval');n(lk,'refreshInterval',21600)
    path.write_bytes(ET.tostring(root,encoding='utf-8',xml_declaration=True))

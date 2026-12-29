"""CPU maps and portable KML/KMZ. Never geolocate hypothetical terrain."""
from xml.etree import ElementTree as ET
import io,zipfile,math
K='http://www.opengis.net/kml/2.2';ET.register_namespace('',K)
def node(parent,name,text=None):
    el=ET.SubElement(parent,'{'+K+'}'+name)
    if text is not None:el.text=str(text)
    return el
def kmz(name,desc,rows,color_field=None,unit=''):
    rows=list(rows);root=ET.Element('{'+K+'}kml');doc=node(root,'Document');node(doc,'name',name);node(doc,'description',desc)
    vals=[float(r[color_field]) for r in rows if color_field and r.get(color_field) is not None and math.isfinite(float(r[color_field]))]
    lo,hi=(min(vals),max(vals)) if vals else (0,1)
    for r in rows:
        lat,lon=float(r['lat']),float(r['lon'])
        if not math.isfinite(lat+lon) or not -90<=lat<=90 or not -180<=lon<=180:continue
        pm=node(doc,'Placemark');label=r.get('name','Coastal sample');v=r.get(color_field) if color_field else None
        node(pm,'name',f'{label}: {v:.3g} {unit}' if isinstance(v,(int,float)) else label)
        node(pm,'description',desc+'\n'+'\n'.join(f'{k}: {v}' for k,v in r.items() if k not in ('lat','lon'))+f'\nlatitude: {lat}\nlongitude: {lon}')
        if r.get('time') and str(r['time']).endswith('Z'):node(node(pm,'TimeStamp'),'when',r['time'])
        t=(float(v)-lo)/(hi-lo) if isinstance(v,(float,int)) and hi>lo else .5;t=max(0,min(1,t))
        style=node(pm,'Style');icon=node(style,'IconStyle');node(icon,'color',f'ff{int(205-150*t):02x}{int(160-70*t):02x}{int(30+210*t):02x}');node(icon,'scale','0.60')
        lab=node(style,'LabelStyle');node(lab,'scale','0.6')
        node(node(pm,'Point'),'coordinates',f'{lon},{lat},0')
    if not doc.findall('{'+K+'}Placemark'):raise ValueError('No valid locations')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('doc.kml',ET.tostring(root,encoding='utf-8',xml_declaration=True))
    return out.getvalue()
def atlas(path,names,network=False):
    root=ET.Element('{'+K+'}kml');doc=node(root,'Document');node(doc,'name','COASTAL-V1.0J | Coastal ecosystems');node(doc,'description','Historical habitat mapping, satellite retrievals and reef heat stress; not field-confirmed bleaching or water safety advice.')
    for f in sorted(names):
        nl=node(doc,'NetworkLink');node(nl,'name',f.removesuffix('.kmz').replace('_',' '));link=node(nl,'Link')
        node(link,'href',('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10j/' if network else '')+f)
        if network:node(link,'refreshMode','onInterval');node(link,'refreshInterval',21600)
    path.write_bytes(ET.tostring(root,encoding='utf-8',xml_declaration=True))
def tile_kmz(rows):
    root=ET.Element('{'+K+'}kml');doc=node(root,'Document');node(doc,'name','GMW v3 source tile coverage');node(doc,'description','GMW v3 tile footprints, not confirmed mangrove area. CC BY 4.0; doi:10.5281/zenodo.6894273.')
    for r in rows:
        w,e,s,n=[float(r[k]) for k in ['west','east','south','north']]
        if not (-180<=w<e<=180 and -90<=s<n<=90):raise ValueError('Invalid tile bounds')
        pm=node(doc,'Placemark');node(pm,'name',r['name']);node(pm,'description','1° source tile coverage, not habitat polygon.')
        st=node(pm,'Style');node(node(st,'LineStyle'),'color','ff469b6a');node(node(st,'PolyStyle'),'color','30469b6a')
        ring=node(node(node(pm,'Polygon'),'outerBoundaryIs'),'LinearRing')
        node(ring,'coordinates',' '.join(f'{x},{y},0' for x,y in [(w,s),(e,s),(e,n),(w,n),(w,s)]))
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('doc.kml',ET.tostring(root,encoding='utf-8',xml_declaration=True))
    return out.getvalue()

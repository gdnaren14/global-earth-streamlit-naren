import xml.etree.ElementTree as E
import zipfile
NS='http://www.opengis.net/kml/2.2'
E.register_namespace('',NS)
def add(p,n,t=None):
    x=E.SubElement(p,'{'+NS+'}'+n); x.text=None if t is None else str(t); return x
def document():
    r=E.Element('{'+NS+'}kml'); d=add(r,'Document'); add(d,'name','Idealized atmospheric circulation'); add(d,'description','Educational synthetic model; not observed winds.'); return r,d
def folder(p,name):
    f=add(p,'Folder'); add(f,'name',name); return f
def line(p,name,points,color):
    m=add(p,'Placemark'); add(m,'name',name); s=add(add(m,'Style'),'LineStyle'); add(s,'color',color); add(s,'width',3); l=add(m,'LineString'); add(l,'altitudeMode','absolute'); add(l,'coordinates',' '.join(','.join(f'{v:.6f}' for v in q) for q in points)); return m
def save(r,path):
    E.ElementTree(r).write(path+'.kml',encoding='utf-8',xml_declaration=True)
    with zipfile.ZipFile(path+'.kmz','w',zipfile.ZIP_DEFLATED) as z:z.write(path+'.kml','doc.kml')

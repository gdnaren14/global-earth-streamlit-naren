import numpy as np
import csv, io, zipfile
import xml.etree.ElementTree as ET

def fields(month):
    if not 1 <= month <= 12: raise ValueError('month must be 1-12')
    lon,lat=np.meshgrid(np.arange(-180,180,5),np.arange(-85,86,5))
    p=np.radians(lat); l=np.radians(lon); s=np.cos(2*np.pi*(month-7)/12)
    t=28-55*np.sin(p)**2+12*s*np.sin(p)
    pressure=1013+12*np.cos(6*p)-5*np.cos(l)*np.cos(p)
    humidity=np.clip(75-35*np.abs(np.sin(p))+10*np.cos(l),0,100)
    u=-8*np.cos(3*p); v=2*np.sin(2*p)*s
    speed=np.hypot(u,v); direction=np.where(speed>1e-9,(270-np.degrees(np.arctan2(v,u)))%360,np.nan)
    rain=np.maximum(0,8*np.exp(-((lat-10*s)/15)**2)*(1+.3*np.cos(l)))
    cloud=np.clip(humidity*.7+rain*2,0,100)
    return dict(latitude=lat.ravel(),longitude=lon.ravel(),temperature=t.ravel(),pressure=pressure.ravel(),humidity=humidity.ravel(),u=u.ravel(),v=v.ravel(),speed=speed.ravel(),direction=direction.ravel(),rain=rain.ravel(),cloud=cloud.ravel())

def export(month,key):
    d=fields(month); values=d[key]; ns='http://www.opengis.net/kml/2.2'; ET.register_namespace('',ns)
    tag=lambda x:f'{{{ns}}}{x}'
    root=ET.Element(tag('kml')); doc=ET.SubElement(root,tag('Document')); ET.SubElement(doc,tag('name')).text=f'Synthetic {key} month {month}'
    for lat,lon,val in zip(d['latitude'],d['longitude'],values):
        if not np.isfinite(val): continue
        p=ET.SubElement(doc,tag('Placemark')); ET.SubElement(p,tag('name')).text=f'{key}: {val:.2f}'; ET.SubElement(ET.SubElement(p,tag('Point')),tag('coordinates')).text=f'{lon},{lat},0'
    kml=ET.tostring(root,encoding='utf-8',xml_declaration=True); b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('doc.kml',kml)
    return kml,b.getvalue()

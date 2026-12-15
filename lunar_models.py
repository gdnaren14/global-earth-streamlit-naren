import numpy as np
import xml.etree.ElementTree as ET
import io, zipfile

def illumination(angle):
    return (1-np.cos(np.radians(angle)))/2

def phase_name(angle):
    names=['New Moon','Waxing Crescent','First Quarter','Waxing Gibbous','Full Moon','Waning Gibbous','Last Quarter','Waning Crescent']
    return names[int(((angle+22.5)%360)//45)]

def tidal_potential(lat,lon,body_lat,body_lon,distance_m,mu):
    p,l,b,d=map(np.radians,(lat,lon,body_lat,body_lon))
    c=np.sin(p)*np.sin(b)+np.cos(p)*np.cos(b)*np.cos(l-d)
    return mu*6371000**2/distance_m**3*(3*c*c-1)/2

def lunar_state(times):
    from astropy.coordinates import get_body,get_sun,GeocentricTrueEcliptic,ITRS
    import astropy.units as u
    moon=get_body('moon',times); sun=get_sun(times)
    frame=GeocentricTrueEcliptic(equinox=times,obstime=times)
    angle=(moon.transform_to(frame).lon.deg-sun.transform_to(frame).lon.deg)%360
    elong=moon.separation(sun).rad
    r=moon.distance.to_value(u.km); R=sun.distance.to_value(u.km)
    phase=np.arctan2(R*np.sin(elong),r-R*np.cos(elong))
    return moon,sun,angle,(1+np.cos(phase))/2,r

def kml_export(points):
    ns='http://www.opengis.net/kml/2.2'; ET.register_namespace('',ns)
    def tag(x): return '{'+ns+'}'+x
    root=ET.Element(tag('kml')); doc=ET.SubElement(root,tag('Document'))
    for name,lat,lon in points:
        p=ET.SubElement(doc,tag('Placemark')); ET.SubElement(p,tag('name')).text=name
        ET.SubElement(ET.SubElement(p,tag('Point')),tag('coordinates')).text=f'{lon},{lat},0'
    data=ET.tostring(root,encoding='utf-8',xml_declaration=True); buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z: z.writestr('doc.kml',data)
    return data,buf.getvalue()


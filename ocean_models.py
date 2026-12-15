import math
import io
import zipfile
import xml.etree.ElementTree as ET

# Schematic paths, longitude/latitude; not measured trajectories.
CURRENTS = {
 'Gulf Stream': ('warm', [(-80,25),(-75,35),(-60,40),(-40,48),(-20,52)]),
 'Labrador': ('cold',[(-55,60),(-55,50),(-48,43)]),
 'Canary': ('cold',[(-15,35),(-20,25),(-24,15)]),
 'Brazil': ('warm',[(-35,-10),(-39,-20),(-48,-32)]),
 'Benguela': ('cold',[(17,-34),(11,-25),(8,-15)]),
 'Kuroshio': ('warm',[(125,22),(130,30),(145,35),(165,40)]),
 'Oyashio': ('cold',[(160,52),(150,45),(145,40)]),
 'California': ('cold',[(-130,45),(-125,35),(-118,25)]),
 'East Australian': ('warm',[(155,-18),(155,-28),(158,-38)]),
 'Humboldt': ('cold',[(-78,-42),(-76,-25),(-82,-8)]),
 'Agulhas': ('warm',[(38,-25),(30,-33),(22,-38)]),
 'Somali': ('seasonal',[(49,0),(52,5),(55,11)]),
 'Indian monsoon': ('seasonal',[(60,5),(75,5),(90,7)]),
 'Antarctic Circumpolar': ('mixed',[(x,-57) for x in range(-180,181,10)])
}

def currents(month):
    if not 1 <= month <= 12: raise ValueError('month must be 1..12')
    return {n:(k,list(reversed(p)) if k=='seasonal' and month in (12,1,2) else list(p)) for n,(k,p) in CURRENTS.items()}

def temperature(lat, month):
    if not -90 <= lat <= 90 or not 1 <= month <= 12: raise ValueError('invalid latitude or month')
    p=math.radians(lat)
    return max(-1.8, 28-30*abs(math.sin(p))**1.5+4*math.sin(p)*math.cos(2*math.pi*(month-8)/12))

def exports(month):
    ns='http://www.opengis.net/kml/2.2'
    ET.register_namespace('',ns)
    def tag(x): return '{'+ns+'}'+x
    root=ET.Element(tag('kml')); doc=ET.SubElement(root,tag('Document'))
    ET.SubElement(doc,tag('name')).text=f'Illustrative ocean currents month {month}'
    colors={'warm':'ff3030ff','cold':'ffff8030','seasonal':'ff30cc30','mixed':'ffcc66cc'}
    for n,(k,p) in currents(month).items():
        pm=ET.SubElement(doc,tag('Placemark')); ET.SubElement(pm,tag('name')).text=n
        ET.SubElement(pm,tag('description')).text='Schematic path, not observed current data.'
        style=ET.SubElement(ET.SubElement(pm,tag('Style')),tag('LineStyle'))
        ET.SubElement(style,tag('color')).text=colors[k]; ET.SubElement(style,tag('width')).text='4'
        line=ET.SubElement(pm,tag('LineString')); ET.SubElement(line,tag('tessellate')).text='1'
        ET.SubElement(line,tag('coordinates')).text=' '.join(f'{x},{y},0' for x,y in p)
    data=ET.tostring(root,encoding='utf-8',xml_declaration=True); b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z: z.writestr('doc.kml',data)
    return data,b.getvalue()

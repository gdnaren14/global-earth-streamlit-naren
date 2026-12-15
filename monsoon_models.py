import math, io, zipfile, xml.etree.ElementTree as ET

PATHS = {
 'Somali jet': [(45,-12),(48,-2),(53,8),(62,14)],
 'Arabian Sea branch': [(53,8),(65,13),(73,17),(76,22)],
 'Bay of Bengal branch': [(88,5),(90,13),(89,21),(84,25),(78,27)],
 'Northeast monsoon': [(83,24),(85,17),(82,12),(79,9)],
}

def monthly(month):
    if not isinstance(month,int) or not 1 <= month <= 12:
        raise ValueError('Month must be 1 to 12')
    season = 'Southwest' if 6 <= month <= 9 else 'Northeast' if 10 <= month <= 12 else 'Transition / winter'
    itcz = 10*math.cos(2*math.pi*(month-7)/12)
    return dict(month=month, season=season, itcz_latitude=itcz, southwest_index=[0,0,0,0.1,0.4,0.8,1,0.95,0.7,0.2,0,0][month-1], northeast_index=[0.2,0,0,0,0,0,0,0,0.1,0.8,1,0.7][month-1])

def paths(month):
    row=monthly(month)
    names=list(PATHS)[:3] if row['season']=='Southwest' else ['Northeast monsoon'] if row['season']=='Northeast' else []
    return {**{n:PATHS[n] for n in names}, 'Illustrative ITCZ':[(x,row['itcz_latitude']) for x in range(30,121,5)]}

def exports(month):
    ns='http://www.opengis.net/kml/2.2'; ET.register_namespace('',ns)
    def t(s): return '{'+ns+'}'+s
    root=ET.Element(t('kml')); doc=ET.SubElement(root,t('Document'))
    ET.SubElement(doc,t('name')).text=f'Schematic monsoon month {month}'
    for name,coords in paths(month).items():
        p=ET.SubElement(doc,t('Placemark')); ET.SubElement(p,t('name')).text=name
        ET.SubElement(p,t('description')).text='Educational schematic; not observed winds.'
        line=ET.SubElement(p,t('LineString')); ET.SubElement(line,t('tessellate')).text='1'
        ET.SubElement(line,t('coordinates')).text=' '.join(f'{x},{y},0' for x,y in coords)
        for label,(x,y) in [('Start',coords[0]),('End',coords[-1])]:
            q=ET.SubElement(doc,t('Placemark')); ET.SubElement(q,t('name')).text=f'{name}: {label}'
            ET.SubElement(ET.SubElement(q,t('Point')),t('coordinates')).text=f'{x},{y},0'
    kml=ET.tostring(root,encoding='utf-8',xml_declaration=True); b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z: z.writestr('doc.kml',kml)
    return kml,b.getvalue()

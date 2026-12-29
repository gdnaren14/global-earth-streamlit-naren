"""KML overlays of actual catalogue metadata; no imagery or measured displacement."""
from xml.etree import ElementTree as ET
from . import catalog as c
NS='http://www.opengis.net/kml/2.2';ET.register_namespace('',NS)
def add(p,n,v=None):
    e=ET.SubElement(p,'{'+NS+'}'+n)
    if v is not None:e.text=str(v)
    return e
def root(name,desc):
    r=ET.Element('{'+NS+'}kml');d=add(r,'Document');add(d,'name',name);add(d,'description',desc);return r,d
def xml(r):return ET.tostring(r,encoding='utf-8',xml_declaration=True)
def footprints(d):
    r,x=root('Satellite catalogue footprints — metadata only',d['checked_utc']+' | No imagery or deformation; retrieval time applies per packet.')
    for p in d['packets']:
        if not p['rows']:continue
        f=add(x,'Folder');add(f,'name',p['region_id']+' / '+p['source']+' / '+p['status'])
        for s in p['rows']:
            m=add(f,'Placemark');add(m,'name',s['id']);add(m,'description',f"Provider retrieval {p['retrieved_utc']} | {p['status']} | {s['start_utc']} to {s['end_utc']} | {s['collection']} | Metadata only")
            multi=add(m,'MultiGeometry')
            for poly in s['polygons']:
                if any(abs(a[0]-b[0])>180 for ring in poly for a,b in zip(ring,ring[1:])):continue
                g=add(multi,'Polygon');add(g,'tessellate',1)
                for i,ring in enumerate(poly):
                    boundary=add(g,'outerBoundaryIs' if i==0 else 'innerBoundaryIs');l=add(boundary,'LinearRing');add(l,'coordinates',' '.join(f'{a},{b},0' for a,b in ring))
    return xml(r)
def events(d):
    r,x=root('Selected USGS seismic event metadata',d['checked_utc']+' | Not measured satellite deformation.')
    for e in d['events']['rows']:
        p=add(x,'Placemark');add(p,'name',e['place']);add(p,'description',f"{e['id']} | M {e['mag']} | {e['time_utc']} | {e['status']} | Reported seismic event only")
        add(add(p,'Point'),'coordinates',f"{e['lon']},{e['lat']},0")
    return xml(r)
def network():
    r,d=root('Satellite metadata refresh links','Requires the GitHub workflow to publish files; no real-time satellite data stream.')
    for key in ('satellite_footprints','selected_events','licsar_frame_footprints'):
        l=add(d,'NetworkLink');add(l,'name',key);q=add(l,'Link');add(q,'href','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqsat_v10e/'+key+'.kml');add(q,'refreshMode','onInterval');add(q,'refreshInterval',3600)
    return xml(r)

def frame_footprints(packet):
    r,x=root('COMET LiCSAR regional frame metadata',str(packet.get('retrieved_utc'))+' | Portal counters may lag; no downloaded interferograms.')
    groups={}
    for q in packet['rows']:
        if q['region_id'] not in groups:
            f=add(x,'Folder');add(f,'name',q['region_id']);groups[q['region_id']]=f
        m=add(groups[q['region_id']],'Placemark');add(m,'name',q['frame_id']);add(m,'description','Portal product count: '+str(q['portal_product_count'])+' | Source: '+packet['source_url']+' | '+packet['status'])
        multi=add(m,'MultiGeometry')
        for poly in q['geometry']:
            g=add(multi,'Polygon');add(g,'tessellate',1)
            for i,ring in enumerate(poly):
                b=add(g,'outerBoundaryIs' if i==0 else 'innerBoundaryIs');l=add(b,'LinearRing');add(l,'coordinates',' '.join(f'{a},{b},0' for a,b in ring))
    return xml(r)

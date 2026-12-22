"""Explicit opt-in KML exports. No credentials in KML or public URLs."""
import xml.etree.ElementTree as ET
from .schema import iso
K="http://www.opengis.net/kml/2.2"
ET.register_namespace("",K)
def ch(p,k,v=None):
    a=ET.SubElement(p,"{"+K+"}"+k)
    if v is not None:a.text=str(v)
    return a
def stations_kml(rows,server_time):
    root=ET.Element("{"+K+"}kml");doc=ch(root,"Document");ch(doc,"name","Seismic research stations — exported snapshot")
    ch(doc,"description","Export time UTC: "+iso(server_time)+". Locations are registry metadata; not proof of operational stations or earthquake location. Research only.")
    for r in rows:
        if not r["publish_kml"]:continue
        p=ch(doc,"Placemark");ch(p,"name",r["label"])
        s=r["latest"];desc=f'{r["station_id"]}; {r["source_kind"]}; location basis: {r["location_basis"]}; enabled credential: {r["enabled"]}.'
        if s:desc+=f' Latest sample UTC: {iso(s["sample_end"])}; samples: {s["samples"]}; unit: {s["units"]}; research data, not verified earthquake shaking.'
        else:desc+=" No waveform archived."
        ch(p,"description",desc);pt=ch(p,"Point");ch(pt,"altitudeMode","clampToGround");ch(pt,"coordinates",f'{r["lon"]},{r["lat"]},0')
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

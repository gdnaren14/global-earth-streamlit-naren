"""Only bundled user-supplied public report marker; no uploaded records."""
from xml.etree import ElementTree as ET
from .evidence import bundled_reports, report_rows

NS="http://www.opengis.net/kml/2.2"
def public_case_kml():
    ET.register_namespace("",NS)
    def add(parent,name,value=None):
        node=ET.SubElement(parent,"{"+NS+"}"+name)
        if value is not None: node.text=str(value)
        return node
    r=report_rows(bundled_reports())[0]
    root=ET.Element("{"+NS+"}kml")
    doc=add(root,"Document"); add(doc,"name","Dakshina Kannada — supplied bulletin (unverified source)")
    p=add(doc,"Placemark"); add(p,"name","Reported M4.0 location — source not verified")
    add(p,"description",f"User-supplied Reviewed label; independent verification pending. Origin UTC {r['origin_utc']}; IST {r['origin_ist']}; reported magnitude {r['magnitude']} (type unspecified), reported depth {r['depth_km']} km. No physical source classification, hazard estimate or alert.")
    add(add(p,"TimeStamp"),"when",r["origin_utc"])
    add(add(p,"Point"),"coordinates",f"{r['longitude']},{r['latitude']},0")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

"""KML surface projections; no underground altitude substitution."""
import xml.etree.ElementTree as ET
from .catalogue import normalize
from live_engine.seismic_v10a.core import TOWNS
from .sources import station_rows
K="http://www.opengis.net/kml/2.2"
def kml_points(rows,title,stations=False):
    ET.register_namespace("",K)
    q=lambda tag:"{"+K+"}"+tag
    root=ET.Element(q("kml"));doc=ET.SubElement(root,q("Document"))
    ET.SubElement(doc,q("name")).text=title
    for row in rows if stations else normalize(rows):
        if stations and row["kind"]!="provider metadata":continue
        p=ET.SubElement(doc,q("Placemark"))
        ET.SubElement(p,q("name")).text=(row["network"]+"."+row["station"] if stations else row["source"]+" "+row["id"])
        ET.SubElement(p,q("description")).text=(
            f'{row["site"]}; Metadata epoch {row["start_utc"]} to {row["end_utc"] or "unspecified"}; telemetry not verified.'
            if stations else f'{row["time_utc"]}; reported depth km: {row["depth_km"]}; magnitude: {row["mag"]} {row.get("mag_type","")}; surface projection only.')
        if not stations:ET.SubElement(ET.SubElement(p,q("TimeStamp")),q("when")).text=row["time_utc"]
        point=ET.SubElement(p,q("Point"))
        ET.SubElement(point,q("altitudeMode")).text="clampToGround"
        ET.SubElement(point,q("coordinates")).text=f'{row["lon"]},{row["lat"]},0'
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

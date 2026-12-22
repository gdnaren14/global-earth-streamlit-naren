from xml.etree.ElementTree import Element,tostring
from live_engine.seismic_v10a.kml import add,NS
def station_kml(rows):
    root=Element("{"+NS+"}kml");doc=add(root,"Document")
    add(doc,"name","EarthScope station registry (not live status)")
    add(doc,"description","Station metadata. Synthetic records excluded. Ended station entries may be historical; not a Karnataka state-network inventory.")
    for r in rows:
        if r.get("data_kind")=="synthetic station":continue
        p=add(doc,"Placemark");add(p,"name",r["network"]+"."+r["station"])
        add(p,"description",f"{r['site']} | {r['start']} to {r['end'] or 'unspecified'} | station registry, not proof of service.")
        add(add(p,"Point"),"coordinates",f"{r['lon']},{r['lat']},0")
    return tostring(root,encoding="utf-8",xml_declaration=True)

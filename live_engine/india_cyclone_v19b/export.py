import io,zipfile,xml.etree.ElementTree as ET
from live_engine.landfall_v19a.export import NS,el,kml_track
from .engine import ni_runs

def export_track(points, rows, gap=12):
    root=ET.Element("{"+NS+"}kml")
    doc=el(root,"Document")
    kind=points[0].kind
    el(doc,"name",f"{kind.upper()} — {points[0].name or points[0].sid} — North Indian Ocean")
    el(doc,"description","Research estimates only. Not an official landfall or cyclone warning. "+("SYNTHETIC training geometry and track." if kind=="synthetic" else "Source coverage and classification limitations apply."))
    for run in ni_runs(points):
        folder=el(doc,"Folder");el(folder,"name","North Indian track segment")
        old=ET.fromstring(kml_track(run,[],"",gap)).find("{"+NS+"}Document")
        for pm in old.findall("{"+NS+"}Placemark"):folder.append(pm)
    for row in rows:
        pm=el(doc,"Placemark");el(pm,"name",f"Estimated {kind} crossing — {row['state']}")
        el(pm,"description",f"Estimated UTC: {row['time']}; bracket {row['start_utc']} to {row['end_utc']}; classification: {row['classification']}; candidate labels: {row['candidate_states'] or 'none'}; source basin: {row['origin']}; not an official landfall.")
        ts=el(pm,"TimeStamp");el(ts,"when",row["time"])
        pt=el(pm,"Point");el(pt,"coordinates",f"{row['lon']},{row['lat']},0")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def kmz(kml):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("doc.kml",kml)
    return out.getvalue()

"""Offline evidence layers; excludes private uploaded data from bundled exports."""
import io,zipfile,html
import xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
from .records import bulletin,historical
from .signals import archived_trace,demo_trace
from .graphics import waveform,fft,spectro,tensor,timeline
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
MODULES=[
("SM001","Official earthquake bulletin importer"),("SM002","Authorized mining record importer"),
("SM003","Quarry activity geographical overlay"),("SM004","Natural earthquake waveform review"),
("SM005","Mining-related waveform review"),("SM006","P/S wave comparison"),
("SM007","Frequency spectrum visualization"),("SM008","Seismic spectrogram analysis"),
("SM009","Multi-station confirmation"),("SM010","Hypocentral depth uncertainty"),
("SM011","Moment tensor visualization"),("SM012","Historical seismicity comparison"),
("SM013","Mining activity correlation"),("SM014","Evidence quality assessment"),
("SM015","Integrated seismic investigation dashboard")]
NOTES=[
"Bundled user/media claims only; neither is an independently authenticated primary bulletin.",
"No mining records are bundled. Authorized intake in Streamlit only.",
"No verified quarry inventory is bundled. Location proximity is not proof.",
"Historical ANMO recording outside Karnataka, not independently source-labelled.",
"No local mining waveform is bundled; operator import required.",
"Analyst-selected phase windows in Streamlit; no automated phase or source decision.",
"Mathematical synthetic signal spectrum; not a source-labelled model.",
"Mathematical synthetic signal spectrogram; not a blast or earthquake model.",
"Original multi-station event data not acquired; compare authorized traces in Streamlit.",
"Reported depth 5 km; uncertainty not supplied. No depth-based conclusion.",
"Idealized tensor visualization, not fitted to a reported event.",
"USGS selected regional archive, not a complete history or hazard assessment.",
"No authenticated mining activity records; no correlation conclusion.",
"Evidence checklist only; not a confidence score or source classifier.",
"Physical source not independently established; expert review required."]
def el(parent,tag,text=None,**attrs):
    e=ET.SubElement(parent,f"{{{NS}}}{tag}",attrs)
    if text is not None:e.text=str(text)
    return e
def safe(s):return html.escape(str(s),quote=True)
def point(parent,name,description,x,y):
    p=el(parent,"Placemark");el(p,"name",name);el(p,"description",safe(description))
    t=el(p,"Point");el(t,"altitudeMode","clampToGround");el(t,"coordinates",f"{x},{y},0");return p
def doc(name,description):
    root=ET.Element(f"{{{NS}}}kml");d=el(root,"Document");el(d,"name",name);el(d,"description",safe(description));return root,d
def xml(r):return ET.tostring(r,encoding="utf-8",xml_declaration=True)
def user_sites_kml(report,sites):
    """Explicit opt-in local download only; no references/timestamps shared in output."""
    root,d=doc("Operator session evidence — keep private","Coordinates and labels supplied by operator, not authenticated. No causal inference. Do not publish without authorization.")
    point(d,"Reported event (unverified)","Reported location only",report["longitude"],report["latitude"])
    for s in sites:point(d,s["site_label"],"Operator-supplied site location; no association established",s["longitude"],s["latitude"])
    return xml(root)
def snapshot_kmz():
    root,d=doc("SEISMIC-MINING-V1.0A | Evidence review","Offline static evidence. Not a live system, blast detector, or event classification.")
    reports=bulletin();meta,rows=historical();public=reports[0]
    charts={}
    for i,((mid,name),note) in enumerate(zip(MODULES,NOTES),1):
        folder=el(d,"Folder");el(folder,"name",mid+" "+name);el(folder,"description",safe(note));el(folder,"visibility","1" if i in (1,12,15) else "0")
        if i==1:
            point(folder,"User-reported Dakshina Kannada event",f"Unverified bulletin; M {public['magnitude']}; reported depth {public['depth_km']} km; not independently classified",public["longitude"],public["latitude"])
        if i==12:
            for r in rows:point(folder,"USGS "+r["id"],f"Reported magnitude {r['mag']} {r['mag_type']}; depth {r['depth_km']} km; source {r['url']}",r["lon"],r["lat"])
        if i in (4,7,8,11):
            f={4:lambda:waveform(archived_trace()),7:lambda:fft(demo_trace()),8:lambda:spectro(demo_trace()),11:lambda:tensor([1,-1,0,0,0,0])}[i]()
            f.suptitle("HISTORICAL / ILLUSTRATIVE — not local-event evidence",fontsize=11)
            f.subplots_adjust(top=.80);buf=io.BytesIO();f.savefig(buf,format="png",dpi=120,bbox_inches="tight");plt.close(f)
            ref=f"charts/{mid}.png";charts[ref]=buf.getvalue()
            o=el(folder,"ScreenOverlay");el(o,"name",mid+" static research chart");el(o,"visibility","0");ic=el(o,"Icon");el(ic,"href",ref)
            el(o,"overlayXY",x="0",y="1",xunits="fraction",yunits="fraction");el(o,"screenXY",x="0.02",y="0.98",xunits="fraction",yunits="fraction");el(o,"size",x="0.55",y="0",xunits="fraction",yunits="pixels")
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",xml(root))
        for n,b in charts.items():z.writestr(n,b)
    return out.getvalue()

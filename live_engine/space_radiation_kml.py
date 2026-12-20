"""KML observation markers at nominal GOES ground reference slots (NOT surface readings)."""
from __future__ import annotations
import argparse, html, io, json, pathlib, zipfile, xml.etree.ElementTree as ET
from .space_radiation_live import DATA,ROOT,SLOTS,SLOT_SOURCE,BASE,observations,latest_rows,series,read,atomic
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def sub(p,tag,value=None,**attrs):
    e=ET.SubElement(p,f"{{{NS}}}{tag}",attrs)
    if value is not None:e.text=str(value)
    return e
def xml(e):return ET.tostring(e,encoding="utf-8",xml_declaration=True)
def doc(name,description):
    r=ET.Element(f"{{{NS}}}kml");d=sub(r,"Document");sub(d,"name",name);sub(d,"description",description);return r,d
NOTE=("NOAA SWPC GOES observed flux at spacecraft. Ground marker is a nominal reference projection; "
      "not an Earth surface reading, release location, dose estimate, or orbital ephemeris. "
      "Colors indicate species only; missing channels are not zero. Time is UTC.")
def marker(parent,r,source,temporal):
    if r["satellite"] not in SLOTS:return False
    p=sub(parent,"Placemark");sub(p,"name",f'GOES-{r["satellite"]} | {r["species"]} {r["energy"]} | {r["role"]}')
    sub(p,"styleUrl","#"+r["species"])
    if temporal:sub(sub(p,"TimeStamp"),"when",r["time_tag"])
    sub(p,"description",f'<b>NOAA SWPC</b><br>Observed: {html.escape(r["time_tag"])} UTC<br>'
        f'Flux: {r["flux"]:.6g} {html.escape(r["unit"])}<br>Provider role: {r["role"]}<br>'
        f'<a href="{html.escape(source,quote=True)}">Provider data</a><br>{NOTE}<br>'
        f'<a href="{SLOT_SOURCE}">Nominal slot source</a>')
    sub(sub(p,"Point"),"coordinates",f'{SLOTS[r["satellite"]]},0,0')
    return True
def styles(d):
    for k,c in [("protons","ff3fa6ff"),("electrons","ffffa048")]:
        s=sub(d,"Style",id=k);st=sub(s,"IconStyle");sub(st,"color",c);sub(st,"scale",1.15)
        label=sub(s,"LabelStyle");sub(label,"scale",0.75)
def kmz(snapshot, species=None, timeline=False):
    name=f"GOES {species or 'particle flux'} | {'timeline' if timeline else 'latest snapshot'}"
    r,d=doc(name,NOTE+f' | archive retrieved {snapshot["retrieved_at"]}')
    styles(d)
    rows=[x for x in observations(snapshot,species) if x["energy_mev"]==(10 if x["species"]=="protons" else 2)]
    rows=rows if timeline else latest_rows(rows)
    count=0
    for key,group in series(rows).items():
        role,sat,sp,en=key
        folder=sub(d,"Folder");sub(folder,"name",f'GOES-{sat} | {role} | {sp} >= {en:g} MeV')
        for x in group: count+=marker(folder,x,snapshot["feeds"][role+"_"+sp]["meta"]["url"],timeline)
    if not count: raise ValueError("No observations with documented nominal slots")
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("doc.kml",xml(r))
    return b.getvalue(),count
def network_link(base, key):
    if not base.startswith("https://") or key not in ("goes_latest","goes_protons","goes_electrons"): raise ValueError("Invalid link")
    r,d=doc("GOES particle flux | published snapshot",NOTE)
    n=sub(d,"NetworkLink");sub(n,"name",key)
    l=sub(n,"Link");sub(l,"href",base.rstrip("/")+"/"+key+".kmz")
    sub(l,"refreshMode","onInterval");sub(l,"refreshInterval",3600)
    return xml(r)
def export(snapshot,dest):
    data={}
    for key,species,timeline in [("goes_latest",None,False),("goes_protons","protons",True),("goes_electrons","electrons",True)]:
        b,count=kmz(snapshot,species,timeline);data[key]=(b,count)
    for k,(b,n) in data.items():
        atomic(pathlib.Path(dest)/(k+".kmz"),b);print(k,n)
    return {k:n for k,(b,n) in data.items()}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--file",type=pathlib.Path,default=DATA/"latest"/"snapshot.json")
    p.add_argument("--dest",type=pathlib.Path,default=ROOT/"google_earth/space_radiation/latest")
    a=p.parse_args();export(read(a.file),a.dest)
if __name__=="__main__":main()

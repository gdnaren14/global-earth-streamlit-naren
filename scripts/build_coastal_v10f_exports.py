"""Regenerate Google Earth Pro KMZ files locally from checked snapshots."""
from pathlib import Path
import json
import pandas as pd
from live_engine.coastal_v10f import providers as p,analysis as a,exports as e
OUT=p.ROOT/"google_earth/coastal_v10f"
def get(n):
    obj,_=p.load(n)
    return pd.DataFrame(obj["rows"]),obj
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    def write(name,d,obj,field,unit,vector=False,description=""):
        fn=OUT/(name+".kmz")
        if d.empty:
            print("No valid matched cells; retain existing layer:",name);return
        fn.write_bytes(e.build(name.replace("_"," "),obj["kind"]+"; "+str(obj["source"])+"; "+description,d.to_dict("records"),field,unit,vector));print(fn.name,len(d))
    for n,col,lat,lon in (("nino","nino34_C",0,-145),("dmi","dmi_C",0,60)):
        d,o=get(n);d=d.tail(1).copy();d["lat"]=lat;d["lon"]=lon;d["site"]="Regional index label (not point measurement)"
        write(n+"_index",d,o,col,"°C",description="Regional aggregate label; not a point measurement.")
    d,o=get("oisst")
    for name,lo,hi in [("arabian_sea_sst",48,78),("bay_of_bengal_sst",80,100)]:
        q=d[d.lon.between(lo,hi)&d.lat.between(5,25)]
        write(name,q,o,"sst_C","°C")
    w,wo=get("weather");m,mo=get("marine");q=a.coupled(w.to_dict("records"),m.to_dict("records"));q=q[q.time==q.time.min()]
    o=dict(kind="Matched marine SST and GFS forecast samples; model estimates; 75 km maximum grid separation",source=[wo["source"],mo["source"]])
    write("ocean_surface_wind",q,o,"wind_speed_10m","m/s",True,"Scaled direction segments, not trajectories.")
    write("bulk_evaporation",q,o,"evap_mm_day","mm/day eq.",description="Neutral bulk estimate; constant transfer coefficient, not actual evaporation measurements.")
    d,o=get("fengal_sst");write("fengal_sst_context",d,o,"sst_C","°C",description="Same-date nearest ocean grid cell to archive track within 75 km.")
    s,so=get("ersst_history");s=s.copy()
    write("monthly_sst_samples",s,so,"sst_C","°C",description="Monthly grid-center history; times indicate month labels.")
    # Local relative links; do not use a private Streamlit server URL.
    from xml.etree import ElementTree as ET
    root=ET.Element("{"+e.K+"}kml");doc=e.node(root,"Document");e.node(doc,"name","COASTAL-V1.0F Ocean–Atmosphere Atlas")
    for f in sorted(OUT.glob("*.kmz")):
        link=e.node(doc,"NetworkLink");e.node(link,"name",f.stem.replace("_"," "));e.node(e.node(link,"Link"),"href",f.name)
    (OUT/"ocean_atmosphere_atlas.kml").write_bytes(ET.tostring(root,encoding="utf-8",xml_declaration=True))
    # Optional public GitHub Raw network links (no secrets). Works only once the files are committed
    # to main and publicly accessible; for private repositories use local atlas instead.
    root=ET.Element("{"+e.K+"}kml");doc=e.node(root,"Document")
    e.node(doc,"name","COASTAL-V1.0F Public GitHub refresh links")
    e.node(doc,"description","Optional public GitHub links. Requires published main-branch KMZ files; local atlas works offline. Model/reference times remain in each layer.")
    for f in sorted(OUT.glob("*.kmz")):
        link=e.node(doc,"NetworkLink");e.node(link,"name",f.stem.replace("_"," "))
        l=e.node(link,"Link");e.node(l,"href","https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10f/"+f.name)
        e.node(l,"refreshMode","onInterval");e.node(l,"refreshInterval","21600")
    (OUT/"ocean_atmosphere_live_network.kml").write_bytes(ET.tostring(root,encoding="utf-8",xml_declaration=True))
if __name__=="__main__":main()

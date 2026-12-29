"""Regenerate independent local and optional public-GitHub KML/KMZ ocean atlas."""
from xml.etree import ElementTree as ET
import pandas as pd
from live_engine.coastal_v10g import providers as p,analysis as a,exports as e
OUT=p.ROOT/"google_earth/coastal_v10g"
def get(n):
    obj,_=p.load(n);return pd.DataFrame(obj["rows"]),obj
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    def write(name,d,obj,field,unit,vector=False,scale=1,desc=""):
        if d.empty:print("No valid rows; leave previous layer",name);return
        (OUT/(name+".kmz")).write_bytes(e.build(name,obj["kind"]+"; "+str(obj["source"])+"; "+desc,d.to_dict("records"),field,unit,vector,scale))
        print(name,len(d))
    d,o=get("sla")
    for n,reg in [("global_geostrophic_currents","Global"),("arabian_sea_currents","Arabian Sea"),("bay_of_bengal_currents","Bay of Bengal"),("somali_current","Somali Current"),("equatorial_indian_ocean_currents","Equatorial Indian Ocean")]:
        q=a.region(d[d.grid==("global" if reg=="Global" else "regional")],reg).dropna(subset=["u_m_s","v_m_s"]).copy()
        q["u"]=q.u_m_s;q["v"]=q.v_m_s;q["speed_m_s"]=a.speed(q.u,q.v)
        if reg!="Global":
            yy=sorted(q.lat.unique());xx=sorted(q.lon.unique());q=q[q.lat.isin(yy[::2])&q.lon.isin(xx[::2])]
        write(n,q,o,"speed_m_s","m/s",True,4 if reg=="Global" else 1,"Absolute geostrophic components, not total surface drift; arrows display scale only.")
    q=d[d.grid=="regional"]
    write("sea_level_anomaly",q,o,"sla_m","m",desc="Sea-level anomaly, not local chart datum or coastal depth.")
    z=pd.DataFrame(o.get("eddy_candidates",[]))
    if not z.empty:write("eddy_height_candidates",z[z.ring_relief_m>=.02],o,"ring_relief_m","m",desc="Height extrema research screening, 9x9 native grid; not tracked or confirmed eddies.")
    f,fo=get("currents");q=f[f.time==f.time.min()].dropna(subset=["ocean_current_velocity","ocean_current_direction"]).copy()
    q["u"],q["v"]=a.to_uv(q.ocean_current_velocity,q.ocean_current_direction)
    write("marine_model_currents",q,fo,"ocean_current_velocity","m/s",True,2,"Sparse total modeled currents including wave/tide components; heading TO.")
    t,to=get("upwelling")
    write("coastal_upwelling_sst",t,to,"sst_C","°C",desc="Paired historical SST samples, proxy only.")
    h,ho=get("mhw");h=h[h.grid=="regional"];latest=h.time.max();daily=h[h.time==latest]
    write("marine_heatwave_daily_category",daily,ho,"category","category",desc="Single-day categories only.")
    last=pd.Timestamp(latest);available={pd.Timestamp(v).date() for v in h.time.unique()}
    if all((last-pd.Timedelta(days=i)).date() in available for i in range(5)):
        z=a.persistent_categories(h.to_dict("records"))
        write("marine_heatwave_5day_streak",z[z.at_least_5_days],ho,"positive_streak_days","days",desc="Latest-day consecutive positive provider categories, lower bound; not validated event catalogue.")
    else:print("Insufficient continuous MHW history; previous persistence layer retained with its original date.")
    try:s,so=get("salinity");nm="smap_salinity"
    except (OSError,ValueError):s,so=get("salinity_climatology");nm="woa_salinity_climatology"
    write(nm,s[s.grid=="regional"],so,"salinity","practical salinity",desc="Climatology if WOA; no fabricated observation date.")
    c,co=get("coastal");c=c.dropna(subset=["sea_level_height_msl"]);c=c.loc[c.groupby("site").sea_level_height_msl.idxmax()]
    write("coastal_model_peak_water_levels",c,co,"sea_level_height_msl","m global MSL",desc="Finite model forecast-window max at offshore points; not storm surge or impact warning.")
    # Always provide the local relative-link atlas and optional public repo links.
    for public in (False,True):
        root=ET.Element("{"+e.K+"}kml");doc=e.node(root,"Document")
        e.node(doc,"name","COASTAL-V1.0G "+("Public GitHub refresh links" if public else "Ocean Dynamics Atlas"))
        e.node(doc,"description","Public main-branch files and six-hour interval required; no secrets." if public else "Local snapshots; keep sibling KMZ files together. Reference and valid timestamps are in layer labels.")
        for f in sorted(OUT.glob("*.kmz")):
            l=e.node(doc,"NetworkLink");e.node(l,"name",f.stem.replace("_"," "));q=e.node(l,"Link")
            e.node(q,"href",("https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10g/" if public else "")+f.name)
            if public:e.node(q,"refreshMode","onInterval");e.node(q,"refreshInterval","21600")
        (OUT/("ocean_dynamics_live_network.kml" if public else "ocean_dynamics_atlas.kml")).write_bytes(ET.tostring(root,encoding="utf-8",xml_declaration=True))
if __name__=="__main__":main()

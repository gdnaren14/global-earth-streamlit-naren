"""Generate self-contained geographic products from bundled actual archives."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from live_engine.coastal_v10d import terrain as t,providers as p,exports as e,hydraulics as h
DATA=p.DATA;OUT=ROOT/"google_earth/coastal_v10d";OUT.mkdir(parents=True,exist_ok=True)
def build():
    raw=(DATA/"archive/etopo_2022_region.csv").read_bytes();m=json.loads((DATA/"archive/terrain_provenance.json").read_text());assert hashlib.sha256(raw).hexdigest()==m["sha256"]
    g=t.dem(raw,True);r=t.drainage(g);to,area,count,term,*_=r
    i,j=np.unravel_index(np.argmax(area),area.shape);mask=t.watershed(g,r,i,j);net=t.network(g,r,200)
    note="NOAA ETOPO 2022, archived 60 arcsec product sampled every third cell (0.05 degrees); EGM2008; unconditioned D8; not real surveyed flow paths/inundation."
    def write(name,raw): (OUT/name).write_bytes(raw)
    write("terrain_etopo.kmz",e.grid_kmz(g,g.z,"ETOPO regional relief",note,"terrain"))
    write("watershed_reference.kmz",e.grid_kmz(g,np.where(mask,1.,np.nan),f"Computed contributing cells at {g.lat[i]:.4f} N {g.lon[j]:.4f} E",note,"winter",0,1))
    write("flow_accumulation.kmz",e.grid_kmz(g,np.log10(np.where(to!=-2,area,np.nan)),"Log10 contributing area km²",note,"viridis"))
    write("drainage_network.kmz",e.network_kmz(net,"D8 cell links, contributing area >=200 km²",note))
    meta=json.loads((DATA/"archive/provenance.json").read_text())["imagery"]
    write("viirs_flood_archive.kmz",e.image_kmz((DATA/"archive/flood_2025-08-15.png").read_bytes(),(65,100,5,30),"VIIRS Combined Flood 3-Day 2025-08-15",meta["provider"]+" archived rendered imagery; no area or official warning inferred"))
    rain,_=p.rainfall_archive();rows=[]
    for x in rain["series"]:
        d=pd.DataFrame({"date_utc":x["date_utc"],"precipitation_mm":x["precipitation_mm"]});_,stats=h.rainfall_summary(d,3)
        rows.append(dict(latitude=x["grid"][0],longitude=x["grid"][1],site=x["site"],daily_p95_mm=round(stats["daily_p95_mm"],2)))
    write("era5_rainfall_percentiles.kmz",e.points_kmz(rows,"ERA5 sample daily rainfall p95 (mm)","Open-Meteo ERA5 2025 model grid point series, empirical statistics, not observed or basin means; source "+rain["source"],"daily_p95_mm"))
    root,doc=e.start("COASTAL-V1.0D research atlas","Open after extracting the entire Google Earth source package. Relative links to locally generated KMZs.")
    for name in sorted(OUT.glob("*.kmz")):
        node=e.sub(doc,"NetworkLink");e.sub(node,"name",name.stem.replace("_"," "));e.sub(e.sub(node,"Link"),"href",name.name)
    from xml.etree.ElementTree import tostring
    write("coastal_watershed_atlas.kml",tostring(root,encoding="utf-8",xml_declaration=True))
    fig,axs=plt.subplots(1,2,figsize=(14,7.5),facecolor="#f5f7fa")
    ax=axs[0];im=ax.imshow(g.z,extent=g.bounds,origin="lower",cmap="terrain",interpolation="nearest")
    ax.add_collection(LineCollection(net[["longitude","latitude","to_longitude","to_latitude"]].to_numpy().reshape(-1,2,2),colors="#14579b",lw=.9,alpha=.9))
    ax.imshow(np.where(mask,1.,np.nan),extent=g.bounds,origin="lower",cmap="winter",vmin=0,vmax=1,alpha=.55)
    ax.scatter(g.lon[j],g.lat[i],marker="x",s=75,c="#ce3e29",label="Selected modeled outlet")
    ax.set_title("Regional relief & computed drainage",loc="left",fontweight="bold");ax.legend(loc="lower right",fontsize=8);fig.colorbar(im,ax=ax,shrink=.7,label="Elevation (m)")
    ax=axs[1];im=ax.imshow(np.log10(np.where(to!=-2,area,np.nan)),extent=g.bounds,origin="lower",cmap="viridis",interpolation="nearest");ax.set_title("D8 contributing area",loc="left",fontweight="bold");fig.colorbar(im,ax=ax,shrink=.7,label="log₁₀ (km²)")
    for ax in axs:ax.set(xlabel="Longitude (°E)",ylabel="Latitude (°N)",aspect=1/np.cos(np.radians(np.mean(g.lat))));ax.grid(alpha=.17)
    fig.suptitle("COASTAL-V1.0D | Karnataka regional watershed reference",fontsize=18,fontweight="bold",x=.045,ha="left",y=.96)
    fig.text(.045,.05,"NOAA ETOPO 2022 • 0.05° archived sampling • Green cells: selected modeled watershed • Blue: D8 links • Not a hydrologically conditioned DEM or flood forecast",fontsize=10)
    fig.subplots_adjust(left=.06,right=.98,bottom=.13,top=.88,wspace=.24)
    fig.savefig(OUT/"watershed_preview.png",dpi=150);plt.close(fig)
    result={"terrain_shape":list(g.z.shape),"positive_land_cells":int((to!=-2).sum()),"interior_pits":int((term=="interior pit").sum()),"largest_computed_upstream_km2":float(area[i,j]),"outlet":[float(g.lat[i]),float(g.lon[j])],"drainage_links_ge_200_km2":len(net),"rainfall_daily_records":sum(len(x["date_utc"]) for x in rain["series"]),"generated_kmz":len(list(OUT.glob("*.kmz")))}
    print(json.dumps(result,indent=2));return result
if __name__=="__main__":build()

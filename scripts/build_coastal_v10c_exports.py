"""Offline build of genuine source geometries and provider archives plus labeled runoff example."""
from pathlib import Path
import sys,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from urllib.parse import urlencode
from xml.etree.ElementTree import Element,tostring
import pandas as pd,matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from live_engine.coastal_v10c import gis,providers as p,exports as x,models
from live_engine.coastal_v10a import kml
from live_engine.coastal_v10b import graphics as g
D=p.DATA;dest=p.ROOT/"google_earth/coastal_v10c";dest.mkdir(exist_ok=True)
r=gis.load_layer("rivers");f=gis.load_layer("reservoirs")
(dest/"global_rivers.kmz").write_bytes(x.river_lines(r,gis.EXTENTS["World"]))
(dest/"karnataka_rivers.kmz").write_bytes(x.river_lines(r,gis.EXTENTS["Karnataka"]))
(dest/"global_reservoirs.kmz").write_bytes(x.polygon_kmz(f,"Natural Earth reservoir atlas","Public-domain generalized 1:10m reservoirs; not dam positions"))
for n,key,unit in [("discharge","river_discharge","m³/s"),("ensemble","river_discharge_median","m³/s"),("rainfall","precipitation_sum","mm/day"),("surge","sea_level_height_msl","m")]:
    try:obj,cat=p.snapshot(n);df=p.rows(obj)
    except ValueError:continue
    (dest/(n+"_provider_samples.kmz")).write_bytes(x.samples(df,n+" provider archive",key,unit,cat+" model data; "+obj["retrieved"]+"; not gauge records",lat="grid_lat",lon="grid_lon",stamp="valid_utc",label="site"))
df=pd.read_csv(D/"archive/lake_powell_monthly_2025.csv").assign(lat=36.94,lon=-111.48)
(dest/"lake_powell_archive.kmz").write_bytes(x.samples(df,"Lake Powell provisional historical table","elevation_ft","ft","USBR published 2025 monthly labels; approximate location, datum unspecified",stamp="provider_date"))
shutil.copyfile(p.ROOT/"google_earth/coastal_v10b/flood_archive.kmz",dest/"viirs_flood_archive.kmz")
sim=models.simulate([0,15,40,80,55,10,0,0,0],250,80,48,3,2).assign(lat=12.87,lon=74.98)
sim["label"]=sim.day.map(lambda q:f"Synthetic day {q}")
(dest/"synthetic_runoff_example.kmz").write_bytes(x.samples(sim,"Teaching scenario (synthetic)","discharge_m3s","m³/s","Uncalibrated synthetic reference simulation; point location is illustration, not basin forecast",label="label"))
root=Element("{"+kml.NS+"}kml");doc=kml.sub(root,"Document");kml.sub(doc,"name","COASTAL-V1.0C modeled river samples")
for n in ["Netravati near Mangaluru","Cauvery near Srirangapatna","Krishna near Almatti"]:
    link=kml.sub(doc,"NetworkLink");kml.sub(link,"name",n);z=kml.sub(link,"Link");kml.sub(z,"href","http://127.0.0.1:8770/discharge.kmz?"+urlencode({"site":n}));kml.sub(z,"refreshMode","onInterval");kml.sub(z,"refreshInterval",900)
(dest/"live_river_discharge_network.kml").write_bytes(tostring(root,xml_declaration=True,encoding="utf-8"))
# Actual regional geometry preview.
ext=gis.EXTENTS["Karnataka"];fig,ax=g.map_base(ext,"Karnataka region • generalized rivers and reservoirs")
ax.add_collection(LineCollection(gis.lines(r,ext),colors="#277eaa",linewidths=1.2));g.polygons(ax,gis.select_geo(f,ext),"#367fa9")
for name in p.KARNATAKA:
    y,z=p.SITES[name];ax.scatter(z,y,c="#df832b",s=30,zorder=5)
    river=name.split(" near ")[0]
    offsets={"Kali":(-10,10),"Aghanashini":(-6,11),"Sharavathi":(-4,-15),"Netravati":(-8,-15),"Bhadra":(8,7),"Hemavathi":(-15,10),"Kabini":(-10,-14),"Cauvery":(12,-10),"Krishna":(8,8),"Tungabhadra":(8,8)}
    ax.annotate(river,(z,y),xytext=offsets.get(river,(6,6)),textcoords="offset points",fontsize=8,color="#324c60")
fig.set_layout_engine(None);fig.subplots_adjust(left=.10,right=.96,top=.90,bottom=.19)
fig.text(.50,.035,"Natural Earth 1:10m geometries • orange points: approximate lookup locations, not gauges",ha="center",fontsize=9)
(p.ROOT/"docs/COASTAL_V1_0C_Watershed_Preview.png").write_bytes(g.png(fig))
print("Hydrology KMZ archive and preview built")

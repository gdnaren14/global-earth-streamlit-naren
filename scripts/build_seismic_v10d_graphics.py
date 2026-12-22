"""Render archive-derived graphics, no synthetic local observations."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from live_engine.seismic_v10d.sources import DATA,ROOT,archive
from live_engine.seismic_v10d.waveforms import geocsv,noise_psd,quality
from live_engine.seismic_v10d.catalogue import bundled
from live_engine.seismic_v10d.exports import kml_points
from live_engine.seismic_v10d.cartography import draw_coastlines
from live_engine.seismic_v10a.core import TOWNS
from live_engine.seismic_v10a.providers import bundled_plates
from pathlib import Path
from xml.etree import ElementTree as ET
S=DATA/"snapshots";G=ROOT/"google_earth/seismic_v10d";G.mkdir(exist_ok=True)
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"axes.labelcolor":"#34465b","axes.titlecolor":"#16344e","text.color":"#16344e"})
fig,ax=plt.subplots(2,1,figsize=(10,7.1),layout="constrained")
w=geocsv((S/"anmo_historical.csv").read_bytes());q=quality(w);f,p=noise_psd(w,512)
fig.suptitle("Historical seismic waveform • IU.ANMO.00.BHZ",fontsize=20,weight="bold")
ax[0].set_title("New Mexico, USA  |  1 January 2025, 00:00–00:02 UTC  |  40 Hz",loc="left",fontsize=11)
ax[0].plot(w["t"]-w["t"][0],w["x"],c="#176b85",lw=.85)
ax[0].set(xlabel="Elapsed seconds from first sample",ylabel="Digital counts")
mask=(f>0)&(p>0);ax[1].loglog(f[mask],p[mask],c="#9b571f",lw=1.5)
ax[1].set(xlabel="Frequency (Hz)",ylabel="PSD (counts²/Hz)",title="Welch noise spectrum • raw counts, not calibrated acceleration")
for a in ax:a.grid(alpha=.17)
fig.supxlabel("EarthScope historical provider data • 4,800 samples • zero detected internal timing gaps • NOT Karnataka",fontsize=9)
fig.savefig(S/"historical_waveform_dashboard.png",dpi=175);plt.close(fig)
d=archive("stations_global");dreg=archive("stations_regional");events=archive("usgs_regional")
fig,ax=plt.subplots(1,2,figsize=(13.4,6.2),layout="constrained")
fig.suptitle("FDSN station metadata & regional earthquake catalogue",weight="bold",fontsize=20)
for a in ax:draw_coastlines(a)
global_rows=[e for e in d["stations"] if e["kind"]=="provider metadata"]
ax[0].scatter([p["lon"] for p in global_rows],[p["lat"] for p in global_rows],marker="v",s=23,c="#246b88",alpha=.8)
ax[0].set(xlim=(-180,180),ylim=(-90,90),xticks=np.arange(-180,181,60),yticks=np.arange(-90,91,30),xlabel="Longitude (°)",ylabel="Latitude (°)",title=f"IU global subset • {len(global_rows)} metadata rows")
for _,cs in bundled_plates():
    xy=np.asarray(cs);ax[1].plot(xy[:,0],xy[:,1],c="#91a3ad",lw=.7)
reg=[e for e in dreg["stations"] if e["kind"]=="provider metadata"]
ax[1].scatter([p["lon"] for p in reg],[p["lat"] for p in reg],marker="v",s=60,c="#246b88",label="Station metadata",zorder=3)
for p in reg:ax[1].annotate(p["network"]+"."+p["station"],(p["lon"],p["lat"]),xytext=(4,6),textcoords="offset points",fontsize=8)
for town,(y,x) in TOWNS.items():ax[1].scatter(x,y,s=30,c="#17806e",marker="^",zorder=4)
# Label the tight town cluster outside the exact markers.
ax[1].annotate("Chikkamagaluru\nHassan\nSakleshpur",(75.85,13.12),xytext=(76.7,13.9),arrowprops=dict(arrowstyle="-",color="#17806e"),fontsize=8,color="#17806e")
e=events["events"];pts=ax[1].scatter([p["lon"] for p in e],[p["lat"] for p in e],c=[p["depth_km"] for p in e],s=40,cmap="plasma",edgecolors="#4a3d52",lw=.5,label="USGS event",zorder=2)
fig.colorbar(pts,ax=ax[1],label="Reported depth (km)",shrink=.68)
ax[1].set(xlim=(72,81),ylim=(8,19),xlabel="Longitude (°)",ylabel="Latitude (°)",title="Southern India • USGS 2015–2025 archive")
ax[1].legend(loc="upper left",fontsize=8)
for a in ax:a.grid(alpha=.18)
fig.supxlabel("Station epochs are not live telemetry. Synthetic-labelled metadata excluded. Natural Earth coastlines; PB2002 static boundaries. Archived reports do not indicate current hazard.",fontsize=9)
fig.savefig(S/"regional_station_dashboard.png",dpi=175);plt.close(fig)
for n,d,key,title in [("stations_global",d,"stations","IU global subset station metadata"),("stations_regional",dreg,"stations","Regional station metadata"),("usgs_regional",events,"events","USGS historical regional events"),("usgs_recent",archive("usgs_recent"),"events","USGS rolling 30-day event snapshot")]:
    (G/(n+".kml")).write_bytes(kml_points(d[key],title+" — "+d["meta"]["retrieved_utc"],key=="stations"))
ns="http://www.opengis.net/kml/2.2";ET.register_namespace("",ns)
tag=lambda x:"{"+ns+"}"+x
root=ET.Element(tag("kml"));doc=ET.SubElement(root,tag("Document"));ET.SubElement(doc,tag("name")).text="Scheduled station metadata and USGS regional reports — V1.0D"
for n in ("stations_regional","usgs_recent"):
    nl=ET.SubElement(doc,tag("NetworkLink"));ET.SubElement(nl,tag("name")).text=n
    link=ET.SubElement(nl,tag("Link"));ET.SubElement(link,tag("href")).text=f"https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/seismic_v10d/{n}.kml"
    ET.SubElement(link,tag("refreshMode")).text="onInterval";ET.SubElement(link,tag("refreshInterval")).text="3600"
ET.ElementTree(root).write(G/"network_links.kml",encoding="utf-8",xml_declaration=True)

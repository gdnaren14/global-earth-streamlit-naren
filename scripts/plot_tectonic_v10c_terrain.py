"""Render actual archived terrain model subset with approximate reference locations."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from live_engine.seismic_v10l import terrain
from live_engine.tectonic_v10a import engine as a
root=Path(__file__).resolve().parents[1]
ys,xs,z,meta=terrain.load_terrain()
fig,ax=plt.subplots(figsize=(11,7.4),facecolor="#f6f7f8")
fig.subplots_adjust(left=.09,right=.85,bottom=.14,top=.84)
fig.text(.09,.94,"Southwestern Karnataka · regional terrain context",fontsize=21,fontweight="bold",color="#203442")
fig.text(.09,.895,"NOAA ETOPO 2022 archived sampled relief | 0.05° spacing | limited regional extent",fontsize=11,color="#48616e")
norm=TwoSlopeNorm(vmin=min(-1,float(z.min())),vcenter=0,vmax=max(1,float(z.max())))
m=ax.pcolormesh(xs,ys,z,shading="auto",cmap="terrain",norm=norm)
cbar=fig.colorbar(m,ax=ax,fraction=.046,pad=.035);cbar.set_label("Model elevation / bathymetry (m)")
ref=a.load("ncs_reviewed_reference.json")
ax.scatter([ref["lon"]],[ref["lat"]],marker="*",s=170,color="#d1353c",edgecolor="white",linewidth=.8,zorder=4,label="Reviewed NCS reference epicentre")
ax.annotate("12.926° N, 75.550° E",(ref["lon"],ref["lat"]),xytext=(22,-28),textcoords="offset points",fontsize=9,bbox=dict(boxstyle="round,pad=.25",fc="#ffffff",alpha=.9),arrowprops=dict(arrowstyle="-",color="#a52e34"))
names=("Chikkamagaluru","Hassan","Kodagu","Dakshina Kannada","Shivamogga","Udupi","Mysuru","Bengaluru Urban")
for d in a.districts():
    if d["district"] not in names:continue
    if ys[0]<=d["lat"]<=ys[-1] and xs[0]<=d["lon"]<=xs[-1]:
        ax.scatter(d["lon"],d["lat"],s=23,color="#173d4f",edgecolor="white",linewidth=.6,zorder=3)
        ax.annotate(d["district"],(d["lon"],d["lat"]),xytext=(4,-14) if d["district"] == "Dakshina Kannada" else (4,4),textcoords="offset points",fontsize=8,color="#173d4f",bbox=dict(boxstyle="round,pad=.13",fc="white",alpha=.72,ec="none"))
ax.set(xlabel="Longitude (°E)",ylabel="Latitude (°N)",xlim=(xs[0],xs[-1]),ylim=(ys[0],ys[-1]))
ax.grid(color="#ffffff",alpha=.23);ax.legend(loc="lower left",framealpha=.92,fontsize=9)
fig.text(.09,.045,"Reference locations only. The star is the fixed NCS reviewed bulletin, not a live feed.\nRelief is not a geological fault, InSAR displacement, hazard or causation map. Source: NOAA NCEI ETOPO 2022; PB2002 project reference catalogue.",fontsize=9,color="#51616a")
p=root/"docs/TECTONIC_V1_0C_Terrain_Context.png";fig.savefig(p,dpi=150);plt.close(fig)
print(p)

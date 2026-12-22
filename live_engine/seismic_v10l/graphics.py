"""Original CPU-rendered scientific plots; no WebGL dependency."""
import json
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from .terrain import ROOT,edges,transect,norm_for

TOWNS={"Chikkamagaluru":(75.77,13.32),"Hassan":(76.10,13.00),"Sakleshpur":(75.78,12.94)}
def base_lines(ax,filename,**kwargs):
    d=json.loads((ROOT/filename).read_text())
    for item in d["features"]:
        g=item["geometry"]
        lines=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []
        for line in lines:
            a=np.asarray(line,dtype=float)[:,:2]
            for b in np.split(a,np.where(abs(np.diff(a[:,0]))>180)[0]+1):
                if len(b)>1:ax.plot(b[:,0],b[:,1],**kwargs)
def coast(ax):
    base_lines(ax,"data/seismic_v10d/assets/coastlines.geojson",color="#8595a4",lw=.65)
def relief(ax,fig,lat,lon,z,annotate=True):
    im=ax.imshow(z,origin="lower",extent=edges(lat,lon),cmap="terrain",norm=norm_for(z),interpolation="nearest",aspect="auto")
    if annotate:
        for n,(x,y) in TOWNS.items():
            ax.scatter(x,y,c="#17212e",s=14,edgecolor="white",linewidth=.5,zorder=3)
            offsets={"Chikkamagaluru":(-4,7),"Hassan":(5,5),"Sakleshpur":(-5,-12)}
            ax.annotate(n,(x,y),xytext=offsets[n],textcoords="offset points",fontsize=8,ha="right" if n!="Hassan" else "left",color="#17212e",bbox=dict(fc="white",alpha=.78,ec="none",pad=1))
    fig.colorbar(im,ax=ax,label="Elevation / bathymetry (m)",shrink=.84)
    ax.set(xlabel="Longitude (°E)",ylabel="Latitude (°N)",title="NOAA ETOPO 2022 • sampled terrain")
    return im
def profile(ax,lat,lon,z,requested):
    y,x,h=transect(lat,lon,z,requested)
    ax.axhline(0,lw=.7,c="#557cb3")
    ax.fill_between(x,0,h,where=h>=0,color="#72936a",alpha=.75)
    ax.fill_between(x,0,h,where=h<0,color="#5c95c4",alpha=.65)
    ax.plot(x,h,c="#253e4d",lw=1)
    ax.set(xlabel="Approximate distance eastward (km)",ylabel="Elevation (m)",title=f"West–east sampled transect · {y:.3f}°N")
    ax.grid(alpha=.18)
    return y
def history(ax,fig,rows):
    coast(ax)
    if rows:
        p=ax.scatter([r["lon"] for r in rows],[r["lat"] for r in rows],c=[r["depth_km"] for r in rows],s=[max(20,25*r["mag"]) for r in rows],cmap="viridis_r",norm=Normalize(0,max(20,max(r["depth_km"] for r in rows))),edgecolor="white",linewidth=.5,zorder=3)
        fig.colorbar(p,ax=ax,label="Reported depth (km)",shrink=.8)
    ax.set(xlim=(72,81),ylim=(8,19),xlabel="Longitude (°E)",ylabel="Latitude (°N)",title="USGS archive • reported earthquake locations")
    ax.grid(alpha=.15)
def depths(ax,rows):
    if rows:
        ax.scatter([r["lon"] for r in rows],[r["depth_km"] for r in rows],s=40,c="#276b94")
    ax.set(xlabel="Longitude (°E)",ylabel="Reported depth (km)",title="Catalogue depth versus longitude",ylim=(max([20]+[r["depth_km"]+2 for r in rows]),min([0]+[r["depth_km"]-1 for r in rows])))
    ax.grid(alpha=.2)
def gnss(ax,rows):
    for key,label,color in [("east_delta_mm","East","#0b7690"),("north_delta_mm","North","#d17730"),("up_delta_mm","Up","#7857a1")]:
        ax.plot(range(len(rows)),[r[key] for r in rows],label=label,c=color,lw=1.5)
    ax.axhline(0,c="#999",lw=.6);ax.legend();ax.grid(alpha=.2)
    ax.set(xlabel="Chronological epoch index (see UTC table)",ylabel="Change from first epoch (mm)",title="Relative ENU displacement")

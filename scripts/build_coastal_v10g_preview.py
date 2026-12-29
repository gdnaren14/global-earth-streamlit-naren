"""Render a provider-data preview with CPU Matplotlib, no web map service."""
import json
import numpy as np,pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm
from live_engine.coastal_v10g import providers as p,analysis as a
def get(k):
    o,_=p.load(k);return pd.DataFrame(o["rows"]),o
def main():
    coast=json.loads((p.DATA/"archive/natural_earth_coastlines.geojson").read_text())["features"]
    plt.rcParams.update({"font.size":10,"axes.titlesize":12,"axes.labelsize":9,"figure.facecolor":"#f6f8fa"})
    fig,axs=plt.subplots(2,2,figsize=(15,10),layout="constrained")
    fig.suptitle("Ocean dynamics & coastal monitoring | COASTAL-V1.0G",fontsize=20,fontweight="bold",color="#173549")
    def base(ax,title):
        for f in coast:
            g=f["geometry"]
            for line in ([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []):
                xy=np.asarray(line)
                if xy[:,0].max()<40 or xy[:,0].min()>105 or xy[:,1].max()<-20 or xy[:,1].min()>30:continue
                ax.plot(xy[:,0],xy[:,1],c="#788187",lw=.55,zorder=1)
        ax.set(xlim=(40,105),ylim=(-20,30),aspect="equal",xlabel="Longitude °E",ylabel="Latitude °N",title=title);ax.set_facecolor("#e7eef3");ax.grid(alpha=.17)
    d,o=get("sla");q=d[d.grid=="regional"];ax=axs[0,0];base(ax,"Mapped sea-level anomaly + geostrophic currents\n"+q.time.iloc[0][:10]+" • NOAA RADS")
    lim=max(.1,q.sla_m.abs().max());sc=ax.scatter(q.lon,q.lat,c=q.sla_m,cmap="coolwarm",vmin=-lim,vmax=lim,s=12,linewidths=0,zorder=2);fig.colorbar(sc,ax=ax,label="SLA (m)",shrink=.75)
    xx=sorted(q.lon.unique());yy=sorted(q.lat.unique());v=q[q.lon.isin(xx[::5])&q.lat.isin(yy[::5])].dropna(subset=["u_m_s","v_m_s"])
    ax.quiver(v.lon,v.lat,v.u_m_s,v.v_m_s,color="#263f54",scale_units="xy",scale=.42,width=.0025,zorder=3)
    d,o=get("mhw");q=d[(d.grid=="regional")&(d.time==d.time.max())];ax=axs[0,1];base(ax,"Daily marine heatwave category\n"+q.time.iloc[0][:10]+" • NOAA Coral Reef Watch")
    cmap=ListedColormap(["#c4dfec","#f5e8a4","#edc15f","#ef8950","#ce3a3a","#831f52"]);norm=BoundaryNorm(np.arange(-.5,6.5,1),6)
    sc=ax.scatter(q.lon,q.lat,c=q.category,cmap=cmap,norm=norm,s=18,linewidths=0);fig.colorbar(sc,ax=ax,label="Category 0–5",ticks=range(6),shrink=.75)
    q,o=get("salinity_climatology");q=q[q.grid=="regional"];ax=axs[1,0];base(ax,"Near-surface practical salinity\nWOA23 December 1991–2020 climate normal, not live")
    sc=ax.scatter(q.lon,q.lat,c=q.salinity,cmap="viridis",s=32,vmin=25,vmax=38,linewidths=0);fig.colorbar(sc,ax=ax,label="Practical salinity",shrink=.75)
    d,o=get("coastal");q=d[d.site=="Mangaluru offshore"];ax=axs[1,1];ax.set_title("Mangaluru offshore • 5-day marine model\nSea level relative to global MSL; not a flood forecast")
    t=pd.to_datetime(q.time,utc=True);ax.plot(t,q.sea_level_height_msl,c="#167c9b",lw=1.8,label="Sea level (global MSL)");ax.set(xlabel="Valid UTC time",ylabel="Sea level (m)");ax.grid(alpha=.22)
    bx=ax.twinx();bx.plot(t,q.wave_height,c="#e28b42",alpha=.85,lw=1.5,label="Significant wave height");bx.set_ylabel("Wave height (m)",color="#a85a19")
    ax.legend(loc="upper left");bx.legend(loc="upper right");fig.autofmt_xdate(rotation=15)
    out=p.ROOT/"google_earth/coastal_v10g/ocean_dynamics_preview.png";out.parent.mkdir(parents=True,exist_ok=True);fig.savefig(out,dpi=150);plt.close(fig);print(out)
if __name__=="__main__":main()

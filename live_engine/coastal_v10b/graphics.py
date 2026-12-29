"""CPU maps; geographic source geometry and explicit sampled points only."""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Polygon
from live_engine.coastal_v10a import coastline, kml

def split_lines(lines):return [part for line in lines for part in kml.split(line)]

def map_base(extent,title,rivers=False):
    w,s,e,n=extent
    fig,ax=plt.subplots(figsize=(10,5.8),layout="constrained")
    ax.set_facecolor("#e1eef5"); ax.add_collection(LineCollection(split_lines(coastline.lines(50)),colors="#62727e",linewidths=.55))
    if rivers: ax.add_collection(LineCollection(split_lines(coastline.rivers()),colors="#3178b8",linewidths=.65))
    ax.set(xlim=(w,e),ylim=(s,n),xlabel="Longitude (°E)",ylabel="Latitude (°N)",title=title)
    ax.grid(alpha=.18); return fig,ax
def polygons(ax,features,color="#64a8cc"):
    for _,g in features:
        for p in [g] if g.geom_type=="Polygon" else g.geoms:
            ax.add_patch(Polygon(p.exterior.coords,closed=True,facecolor=color,edgecolor="#356681",lw=.45,alpha=.3))
            for r in p.interiors: ax.add_patch(Polygon(r.coords,closed=True,facecolor=ax.get_facecolor(),edgecolor="#356681",lw=.3))
def scalar(extent,df,value,title,unit,cmap="viridis",limits=None):
    fig,ax=map_base(extent,title)
    d=df.dropna(subset=[value])
    if d.empty: return fig
    kw={} if limits is None else dict(vmin=limits[0],vmax=limits[1])
    p=ax.scatter(d.lon,d.lat,c=d[value],s=10 if len(d)>500 else 75,marker="s",cmap=cmap,**kw)
    fig.colorbar(p,ax=ax,label=unit,shrink=.82)
    return fig
def png(fig):
    out=io.BytesIO();fig.savefig(out,format="png",dpi=145);plt.close(fig);return out.getvalue()

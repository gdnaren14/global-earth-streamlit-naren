"""Dataset-derived overview, not a model forecast or simulated shoreline."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from live_engine.coastal_v10a import coastline as c
root=Path(__file__).resolve().parents[1]
bg="#f4f7f8"; ocean="#15384b"; coast="#b8dfd6"; river="#4ca9ef"
fig,axs=plt.subplots(1,2,figsize=(14,6.4),facecolor=bg,gridspec_kw={"width_ratios":[1.7,1]})
fig.subplots_adjust(left=.065,right=.97,bottom=.20,top=.78,wspace=.16)
fig.text(.065,.93,"Coastal Earth observatory",size=25,weight="bold",color="#183645")
fig.text(.065,.87,"Natural Earth coastline, major waterways and reference locations",size=13,color="#3f6273")
def layer(ax,lines,color,width):
    # Geographic lines split across antimeridian to avoid spurious lines.
    parts=[]
    for line in lines:
        arr=[]
        for x,y in line:
            if arr and abs(x-arr[-1][0])>180:
                if len(arr)>1:parts.append(arr)
                arr=[]
            arr.append((x,y))
        if len(arr)>1:parts.append(arr)
    ax.add_collection(LineCollection(parts,colors=color,linewidths=width,alpha=.95))
def setup(ax,extent,title):
    ax.set_facecolor(ocean);ax.set_xlim(*extent[:2]);ax.set_ylim(*extent[2:]);ax.set_xlabel("Longitude (°)");ax.set_ylabel("Latitude (°)")
    ax.set_title(title,loc="left",fontsize=14,weight="bold",color="#183645",pad=12);ax.grid(color="#ffffff",alpha=.12)
ax=axs[0];setup(ax,(-180,180,-80,85),"Global · 1:110m coastline")
layer(ax,c.lines(),coast,.65);layer(ax,c.rivers(),river,.35)
for n,(y,x) in c.SITES.items():ax.scatter(x,y,s=16,c="#f4bf5d",edgecolors="#ffffff",linewidths=.4,zorder=3)
ax=axs[1];setup(ax,(72.3,77.5,11.5,16),"Karnataka and west coast · 1:50m")
layer(ax,c.lines(50),coast,1.4);layer(ax,c.rivers(),river,.9)
for n in ["Karwar, India","Goa, India","Udupi, India","Mangaluru, India"]:
    y,x=c.SITES[n];ax.scatter(x,y,s=27,c="#f4bf5d",edgecolors="white",linewidths=.5,zorder=3)
    # Vertical offsets separate Udupi and Mangaluru labels.
    offset=(6,7 if n.startswith("Udupi") else -12 if n.startswith("Mangaluru") else 5)
    ax.annotate(n.split(",")[0],(x,y),xytext=offset,textcoords="offset points",fontsize=10,color="white",bbox=dict(boxstyle="round,pad=.15",fc=ocean,ec="none",alpha=.8))
items=[Line2D([0],[0],color=coast,lw=2,label="Generalized coastline"),Line2D([0],[0],color=river,lw=2,label="Major river/lake centerlines"),Line2D([0],[0],marker="o",color="none",markerfacecolor="#f4bf5d",markeredgecolor="#698491",label="Approximate reference location")]
fig.legend(handles=items,loc="upper left",bbox_to_anchor=(.065,.080),ncol=3,frameon=False,fontsize=10,labelcolor="#274552")
fig.text(.065,.022,"Data: Natural Earth public-domain vector layers. Not a navigation chart, flood map or local shoreline survey. Some small islands and waterways are omitted.",size=9,color="#446473")
out=root/"docs/COASTAL_V1_0A_Coastline_Atlas.png";fig.savefig(out,dpi=150);plt.close(fig);print(out)

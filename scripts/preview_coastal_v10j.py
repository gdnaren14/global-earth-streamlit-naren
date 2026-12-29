"""Create scientific overview from bundled provider archives (not a live map)."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm,ListedColormap,BoundaryNorm
from live_engine.coastal_v10j import providers as p,analysis as a
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.titlesize':11,'axes.titleweight':'bold','axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#334155','axes.edgecolor':'#9aa9b7','xtick.color':'#334155','ytick.color':'#334155','figure.facecolor':'#f7fafb'})
fig,axes=plt.subplots(2,3,figsize=(16,9),layout='constrained')
fig.suptitle('COASTAL-V1.0J  |  Ecosystems and marine water quality\nProvider-derived coastal datasets • scientific overview • dates differ by product',fontsize=19,fontweight='bold',color='#163d50')
features=json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())['features']
def mapbase(ax,box):
    ax.set_facecolor('#ebf4f5');ax.set(xlim=box[:2],ylim=box[2:],xlabel='Longitude (°)',ylabel='Latitude (°)',aspect='equal')
    for f in features:
        g=f['geometry'];ls=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for l in ls:
            v=np.asarray(l)
            if v[:,0].max()<box[0] or v[:,0].min()>box[1] or v[:,1].max()<box[2] or v[:,1].min()>box[3]:continue
            for s in np.split(v,np.where(abs(np.diff(v[:,0]))>180)[0]+1):
                if len(s)>1:ax.plot(s[:,0],s[:,1],c='#94a3b8',lw=.45,zorder=1)
    ax.grid(alpha=.13)
ax=axes[0,0];d=a.frame(p.load('gmw_history')[0]);d=d[d.code=='GLOBAL'].sort_values('year')
ax.fill_between(d.year,d.ci_low_km2/1000,d.ci_high_km2/1000,color='#b7dfcf',alpha=.65,label='Published confidence bounds')
ax.plot(d.year,d.area_km2/1000,'o-',color='#127660',lw=2,ms=4,label='Mapped extent');ax.set(title='Global mangrove extent | GMW v3',xlabel='Mapped epoch (11 observations)',ylabel='Area (thousand km²)');ax.grid(alpha=.2);ax.legend(fontsize=8,loc='best')
ax=axes[0,1];d=a.frame(p.load('fsi_karnataka')[0]);idx=np.arange(len(d));ax.bar(idx-.18,d.area_2021_km2,.36,color='#a4c7bf',label='2021 revised');ax.bar(idx+.18,d.area_2023_km2,.36,color='#087d72',label='2023');ax.set_xticks(idx,['Dakshina\nKannada','Uttara\nKannada','Udupi']);ax.set(title='Karnataka mangroves | FSI ISFR 2023',ylabel='Mapped area (km²)');ax.legend(fontsize=8);ax.grid(axis='y',alpha=.15)
ax=axes[0,2];ar,m=p.load_pair();state,lat,lon,stats=a.gmw_masks(ar,m);s=m['sources'][0]['transform'][0];mapbase(ax,(lon[0]-s/2,lon[-1]+s/2,lat[-1]-s/2,lat[0]+s/2))
ax.imshow(np.ma.masked_where(state!=3,state),extent=(lon[0]-s/2,lon[-1]+s/2,lat[-1]-s/2,lat[0]+s/2),cmap=ListedColormap(['#147b58']),zorder=3);ax.set_title('Mangaluru crop | GMW 1996 and 2020\n895 coincident mapped pixels',fontsize=10)
ax=axes[1,0];d=a.frame(p.load('reef_stations')[0]);mapbase(ax,(-180,180,-42,42));cm=ListedColormap(['#c5cdd1','#ffd166','#e68a38','#d54a41','#982f49','#652367','#341946','#110e39']);sc=ax.scatter(d.lon,d.lat,c=d.stress_code,cmap=cm,norm=BoundaryNorm(np.arange(-.5,8.5),8),s=20,linewidth=0,zorder=2);bar=fig.colorbar(sc,ax=ax,shrink=.8,ticks=range(8),orientation='horizontal',pad=.12);bar.ax.set_xticklabels(['None','Watch','Warn','A1','A2','A3','A4','A5'],fontsize=7);ax.set_title('NOAA reef regional heat stress\n214 virtual stations | 23 Dec 2026',fontsize=10)
for ax,key,title,date,unit,cmap in [(axes[1,1],'chl_recent_karnataka','NOAA-20 chlorophyll-a','22 Dec 2026','mg/m³','viridis'),(axes[1,2],'spm_karnataka','Archived particulate matter','5 Nov 2026','mg/L','YlOrBr')]:
    d=a.frame(p.load(key)[0]);mapbase(ax,(71.9,75.65,11.9,15.65));v=d.value;sc=ax.scatter(d.lon,d.lat,c=v,cmap=cmap,norm=LogNorm(vmin=max(v[v>0].min(),1e-9),vmax=v.max()),s=12,marker='s',linewidths=0,zorder=2);fig.colorbar(sc,ax=ax,label=unit+' (log scale)',shrink=.8);ax.set_title(title+' | Karnataka offshore\n'+date+' • sampled valid cells',fontsize=10)
fig.supxlabel('GMW v3 / FSI ISFR 2023 / NOAA CRW / NOAA CoastWatch / Natural Earth 1:50m   •   Research visualization; satellite proxies are not field-confirmed ecological hazards.',fontsize=9,color='#334155')
fig.savefig(sys.argv[1] if len(sys.argv)>1 else 'COASTAL_V1_0J_Scientific_Preview.png',dpi=165,bbox_inches='tight')

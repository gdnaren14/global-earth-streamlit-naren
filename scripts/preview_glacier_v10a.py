from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
import numpy as np
from shapely.geometry import shape
from live_engine.glacier_live_v10a import inventory as i,velocity as v,ARCH,ROOT
d,m=i.load();h=d[d.o1region.isin(i.HMA)];p,meta=v.bundled();z=v.read(p,stride=4)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.titlepad':10})
fig=plt.figure(figsize=(15,10),facecolor='#f5f7fa',layout='constrained')
gs=fig.add_gridspec(2,2);a,b,c,e=[fig.add_subplot(gs[i,j]) for i,j in [(0,0),(0,1),(1,0),(1,1)]]
fig.suptitle('GLOBAL & HIMALAYAN GLACIER MONITORING  |  V1.0A',fontsize=21,fontweight='bold',color='#163b55')
def map_base(ax,bounds):
 for f in json.loads((ARCH/'world_coastlines.geojson').read_text())['features']:
  geom=shape(f['geometry'])
  for g in (geom.geoms if hasattr(geom,'geoms') else [geom]):
   if g.geom_type=='LineString':ax.plot(*g.xy,color='#8198a9',lw=.5)
 ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[1],bounds[3]),xlabel='Longitude °E',ylabel='Latitude °N');ax.set_facecolor('#e8f1f7')
for ax,data,bounds,title in [(a,d.iloc[::4],(-180,-90,180,90),'01   Global RGI 7 — 274,531 records'),(b,h.iloc[::3],(65,25,105,47),'02   High Mountain Asia — 131,762 records')]:
 map_base(ax,bounds)
 sc=ax.scatter(data.cenlon,data.cenlat,c=data.area_km2,cmap='viridis',norm=LogNorm(vmin=.01,vmax=100),s=2,alpha=.7,rasterized=True)
 ax.set_title(title,loc='left');fig.colorbar(sc,ax=ax,label='Reference area (km²)',shrink=.8)
 ax.text(.01,.01,'Reference centroids • sampled for display • not current extent',transform=ax.transAxes,fontsize=8,color='#1e4357',bbox={'facecolor':'white','alpha':.85,'edgecolor':'none'})
t=i.mass_series();c.plot(t.year,t['gt'],color='#11789e',lw=1.6);c.fill_between(t.year,t['gt']-t.gt_sigma,t['gt']+t.gt_sigma,color='#8ac0d7',alpha=.4);c.axhline(0,color='#9eabb5',lw=.8);c.set(xlabel='Hydrological end year',ylabel='Mass change (Gt/year)');c.set_title('03   WGMS global annual mass change, 1976–2025',loc='left');c.text(.03,.04,'Annual estimates with provider uncertainty\n2025: −408.1 ± 67.2 Gt',transform=c.transAxes,color='#163b55',fontsize=10,bbox={'facecolor':'white','edgecolor':'#c6d5df','boxstyle':'round,pad=.4'})
q=e.pcolormesh(z['x']/1000,z['y']/1000,z['speed'],shading='nearest',cmap='magma',vmin=0,vmax=max(1,np.nanpercentile(z['speed'],98)))
fig.colorbar(q,ax=e,label='Annualized m/year (98th pct. cap)',shrink=.8);e.set(xlabel='UTM zone 44N easting (km)',ylabel='Northing (km)',aspect='equal');e.set_title('04   Actual ITS_LIVE image-pair surface motion',loc='left');e.text(.02,.02,'19–24 Dec 2026 • error ≤ 200 m/year\nNo glacier mask • not glacier-average speed',transform=e.transAxes,color='#163b55',fontsize=9,bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
fig.savefig(ROOT/'GLACIER_LIVE_V1_0A_Verification_Preview.png',dpi=145,bbox_inches='tight')

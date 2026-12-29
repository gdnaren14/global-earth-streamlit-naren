"""Six-panel scientific preview from the verified provider datasets."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from live_engine.coastal_v10k import providers as p,analysis as a
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.titlesize':11,'axes.titleweight':'bold','axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#334155','axes.edgecolor':'#9aa9b7','xtick.color':'#334155','ytick.color':'#334155','figure.facecolor':'#f7fafb'})
fig,axes=plt.subplots(2,3,figsize=(16,9),layout='constrained')
fig.suptitle('COASTAL-V1.0K | Marine pollution research\nObserved sample coverage • published model estimates • catalogue coverage',fontsize=19,fontweight='bold',color='#163d50')
features=json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())['features']
def base(ax,box):
    ax.set_facecolor('#ebf4f5');ax.set(xlim=box[:2],ylim=box[2:],xlabel='Longitude (°)',ylabel='Latitude (°)',aspect='equal')
    for f in features:
        g=f['geometry'];ls=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for l in ls:
            v=np.asarray(l)
            if v[:,0].max()<box[0] or v[:,0].min()>box[1] or v[:,1].max()<box[2] or v[:,1].min()>box[3]:continue
            for s in np.split(v,np.where(abs(np.diff(v[:,0]))>180)[0]+1):
                if len(s)>1:ax.plot(s[:,0],s[:,1],c='#9caebb',lw=.4,zorder=1)
    ax.grid(alpha=.12)
m=a.frame(p.load('microplastics')[0]);r=a.frame(p.load('river_plastic')[0]);w=a.frame(p.load('cwqi')[0])
ax=axes[0,0];base(ax,(-180,180,-75,90));ax.scatter(m.lon,m.lat,c='#12859e',s=2.5,alpha=.6,linewidth=0,zorder=2);ax.set_title('NOAA microplastics archive coverage\n22,530 records | 1972–2023 | mixed methods')
ax=axes[0,1];base(ax,(-180,180,-65,75));d=a.ranked_rivers(r,2000);sc=ax.scatter(d.lon,d.lat,c=np.log10(1+d.tonnes_per_year),s=8,cmap='magma',linewidth=0,zorder=2);bar=fig.colorbar(sc,ax=ax,orientation='horizontal',shrink=.8,pad=.1);bar.set_label('log₁₀(1 + modeled tonnes/year)');ax.set_title('Meijer et al. 2021 model\nHighest 2,000 estimates (of 31,819)')
ax=axes[0,2];base(ax,p.REGIONS['Karnataka-region window']);d=a.region(r,'Karnataka-region window');sc=ax.scatter(d.lon,d.lat,c=np.log10(1+d.tonnes_per_year),s=19,cmap='magma',linewidth=0,zorder=2);fig.colorbar(sc,ax=ax,shrink=.8,label='log₁₀(1 + t/year)');ax.set_title('Karnataka-region rectangle\n141 modeled outfalls | includes neighbors')
ax=axes[1,0];d=w[w.state=='Karnataka'].sort_values('year');xs=np.arange(3);ax.bar(xs-.18,d[['shore','nearshore','offshore']].iloc[0],.36,color='#a4c7bf',label='2022–23');ax.bar(xs+.18,d[['shore','nearshore','offshore']].iloc[1],.36,color='#087d72',label='2023–24');ax.set_xticks(xs,['Shore','Nearshore','Offshore']);ax.set_ylim(0,100);ax.set_ylabel('Official CWQI score');ax.set_title('Karnataka coastal water index\nNCCR/MoSPI | changed site coverage');ax.legend();ax.grid(axis='y',alpha=.17)
ax=axes[1,1];o=p.load('ospar_beach_litter')[0];d=a.frame(o);base(ax,(-30,35,35,73));sc=ax.scatter(d.lon,d.lat,c=np.log10(1+d.median_total_count),s=24,cmap='cividis',linewidth=0,zorder=2);fig.colorbar(sc,ax=ax,shrink=.8,label='log₁₀(1 + median items)');ax.set_title('OSPAR beach litter archive\n114 NE Atlantic sites | 2018–2020')
ax=axes[1,2];o=p.load('sar_catalogue')[0];base(ax,p.REGIONS['Karnataka-region window'])
for r in o['rows']:
    g=r['geometry'];seq=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
    for rings in seq:
        for ring in rings:
            v=np.asarray(ring);ax.plot(v[:,0],v[:,1],lw=1,color='#cf7830',alpha=.6)
ax.set_title(f"Sentinel-1 GRD catalogue footprints\n{len(o['rows'])} scenes | latest {o['valid_through'][:10]} | NOT oil detections")
fig.supxlabel('Source: NOAA NCEI • Meijer et al. 2021 • MoSPI/NCCR • OSPAR • Copernicus Data Space catalogue • Natural Earth 1:50m',fontsize=9,color='#334155')
fig.savefig(sys.argv[1] if len(sys.argv)>1 else 'COASTAL_V1_0K_Scientific_Preview.png',dpi=165,bbox_inches='tight')

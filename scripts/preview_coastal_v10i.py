"""Render provenance-labeled overview of historical/model datasets."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from live_engine.coastal_v10i import providers as p,analysis as a
import json
def build(out):
    fig,ax=plt.subplots(2,2,figsize=(14,10),layout='constrained',facecolor='#f6f8fa')
    fig.suptitle('COASTAL-V1.0I  |  Coastal geomorphology research atlas',fontsize=20,fontweight='bold',color='#17354b')
    coast=json.loads((p.ARCH/'natural_earth_coastlines.geojson').read_text())['features']
    h=pd.DataFrame(p.load('heritage')[0]['rows']);h=h[h.linearity=='StrongLin'];t=ax[0,0]
    for f in coast:
        g=f['geometry'];lines=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for l in lines:
            v=np.array(l)
            for seg in np.split(v,np.where(abs(np.diff(v[:,0]))>180)[0]+1):
                if len(seg)>1:t.plot(seg[:,0],seg[:,1],color='#aab9bf',lw=.35,zorder=0)
    s=t.scatter(h.lon,h.lat,c=h.rate_m_year.clip(-5,5),cmap='coolwarm',vmin=-5,vmax=5,s=6,linewidths=0)
    t.set(title='Selected heritage sites · 7,087 strong-linear transects',xlim=(-180,180),ylim=(-80,85),xlabel='Longitude (°)',ylabel='Latitude (°)');fig.colorbar(s,ax=t,label='Historical rate (m/year; clipped ±5)',shrink=.8)
    b=p.load('bathy')[0];t=ax[0,1];from matplotlib.colors import LinearSegmentedColormap,TwoSlopeNorm
    cm=LinearSegmentedColormap.from_list('relief',['#153b70','#327eb3','#b1ddea','#8cba8a','#c6b78a','#82745a']);m=t.pcolormesh(b['lon'],b['lat'],b['z'],cmap=cm,norm=TwoSlopeNorm(vcenter=0,vmin=np.min(b['z']),vmax=np.max(b['z'])),shading='auto');fig.colorbar(m,ax=t,label='ETOPO elevation (m, positive up)',shrink=.8);t.contour(b['lon'],b['lat'],b['z'],levels=[0],colors='#335566',linewidths=.7)
    w=a.wave_frame(p.load('wave')[0]);q=w[w.time==w.time.min()];d=q[q.name.str.contains('Mangaluru|Udupi|Honnavar|Karwar')]
    t.scatter(d.lon,d.lat,c='#ed4e32',s=36,edgecolors='white')
    for r in d.itertuples():t.annotate(r.name.split()[0],(r.lon,r.lat),xytext=(5,4),textcoords='offset points',fontsize=8)
    t.set(title='Karnataka coastal relief · ETOPO 2022 sampled grid',xlabel='Longitude (°)',ylabel='Latitude (°)')
    ar,m=p.load_pair();v,masks=a.waterline_pair(ar,m);t=ax[1,0]
    _,va,wa=masks[1];t.imshow(np.where(va,wa,np.nan),cmap='BrBG_r',vmin=0,vmax=1,extent=[ar['x'][0],ar['x'][-1],ar['y'][-1],ar['y'][0]])
    t.scatter(v.x_a,ar['y'][v.row],s=1.8,c='#e89e27',label='18 Dec 2019 candidate');t.scatter(v.x_b,ar['y'][v.row],s=1.4,c='#bd3b52',label='13 Dec 2025 candidate')
    t.ticklabel_format(style='plain',useOffset=False);t.legend(loc='lower right',fontsize=8)
    t.set(title='Mangaluru · SCL waterline candidates, not erosion',xlabel='UTM east (m)',ylabel='UTM north (m)')
    t=ax[1,1]
    for name in ['Mangaluru offshore','Udupi offshore','Honnavar offshore','Karwar offshore']:
        z=w[w.name==name];t.plot(pd.to_datetime(z.time),z.power_kw_m,label=name.split()[0])
    t.legend(ncol=2);t.set(title='Offshore modeled wave energy proxy · 25–27 Dec 2026 UTC',ylabel='Deep-water mean-period proxy (kW/m)',xlabel='Forecast valid time (UTC)');t.grid(alpha=.2);t.tick_params(axis='x',rotation=20)
    for t in ax.ravel():t.spines[['right','top']].set_visible(False)
    fig.savefig(out,dpi=150);plt.close(fig)
if __name__=='__main__':build(Path(sys.argv[1]))

from live_engine.coastal_v10f import providers as p,analysis as a
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np,pandas as pd,json
def d(k):return pd.DataFrame(p.load(k)[0]['rows'])
fig=plt.figure(figsize=(15,10.5),facecolor='#f4f7fa',layout='constrained');gs=fig.add_gridspec(2,2,height_ratios=[1.65,1])
fig.suptitle("Ocean–atmosphere coupling | COASTAL-V1.0F",fontweight='bold',fontsize=21,color='#163249')
ax=fig.add_subplot(gs[0,:]);ax.set_facecolor('#e4eef3')
coast=json.loads((p.DATA/'archive/natural_earth_coastlines.geojson').read_text())
for f in coast['features']:
 xy=np.array(f['geometry']['coordinates'])
 if xy[:,0].max()>=48 and xy[:,0].min()<=102 and xy[:,1].max()>=4 and xy[:,1].min()<=26:ax.plot(xy[:,0],xy[:,1],c='#61727c',lw=.7)
s=d('oisst');h=ax.scatter(s.lon,s.lat,c=s.sst_C,cmap='turbo',s=42,edgecolors='none');fig.colorbar(h,ax=ax,label='°C',shrink=.65)
ax.set(xlim=(48,102),ylim=(4,26),aspect='equal',xlabel='Longitude °E',ylabel='Latitude °N',title=f"NOAA OISST • {s.time.iloc[0]}\nSampled analysis, 1° centers (land cells omitted)");ax.grid(alpha=.22)
for name,x,y in [('ARABIAN SEA',57,18),('BAY OF BENGAL',84.5,19)]:ax.text(x,y,name,fontsize=10,color='#17344b',fontweight='bold',bbox=dict(facecolor='white',alpha=.78,edgecolor='none',pad=3))
ax=fig.add_subplot(gs[1,0]);n=d('nino');n=n[n.time>='2020'];m=d('dmi');m=m[m.time>='2020'];ax.plot(pd.to_datetime(n.time),n.nino34_C,label='Niño 3.4 (CPC)',c='#c96c35');ax.plot(pd.to_datetime(m.time),m.dmi_C,label='DMI (PSL)',c='#166a8b');ax.axhline(0,c='#a8b4bf',lw=.8);ax.set(ylabel='Anomaly °C',title='Published monthly climate indices');ax.grid(alpha=.2);ax.legend(loc='upper left')
ax=fig.add_subplot(gs[1,1]);c=a.climatology(d('ersst_history').to_dict('records'),d('rain_history').to_dict('records'),list(p.PAIR_POINTS)[0]);b=ax.bar(c.index,c.mean_rain,color='#528ba9',alpha=.8,label='Mangaluru rain');ax.set(ylabel='Mean monthly rainfall (mm)',xlabel='Calendar month',xticks=range(1,13),title='2023–2025 sample-period climatology');ax2=ax.twinx();ax2.plot(c.index,c.mean_sst,'o-',c='#c96c35',label='Offshore SST');ax2.set_ylabel('SST °C',color='#a65121');ax.legend(loc='upper left');ax2.legend(loc='upper right')
fig.savefig(p.ROOT/'google_earth/coastal_v10f/ocean_atmosphere_preview.png',dpi=150)

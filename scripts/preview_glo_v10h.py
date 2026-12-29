from pathlib import Path
import sys,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt,numpy as np,pandas as pd
from matplotlib.collections import LineCollection
from PIL import Image
from live_engine.glo_live_v10h.science import basins,point_table,discharge_table,viirs
from live_engine.glo_live_v10h.io import get
fig=plt.figure(figsize=(13,8),facecolor='#f3f5f8');gs=fig.add_gridspec(2,2,top=.86,bottom=.15,left=.08,right=.96,hspace=.38,wspace=.22)
fig.text(.08,.94,'Himalayan Basin Observatory',fontsize=25,weight='bold',color='#172e43')
fig.text(.08,.90,'GLO-LIVE-V1.0H  |  Research snapshot '+get('discharge')['retrieval_date']+' UTC  |  Not an emergency warning',fontsize=10,color='#596779')
ax=fig.add_subplot(gs[0,:]);ids=['indus','ganga','brahmaputra','yarlung','koshi','gandaki','karnali']
for id in ids:
 p,g=basins()[id];polys=[g] if g.geom_type=='Polygon' else g.geoms
 ax.add_collection(LineCollection([np.asarray(z.exterior.coords) for z in polys],colors='#287e96',linewidths=.95,alpha=.7))
for _,r in point_table().iterrows():
 ax.scatter(r.grid_lon,r.grid_lat,s=23,c='#d17b36',zorder=5);ax.annotate(r.basin_id,(r.grid_lon,r.grid_lat),xytext=(-22,-17) if r.basin_id=='teesta' else (4,7),textcoords='offset points',fontsize=8)
ax.set(xlim=(65,99),ylim=(22,39),xlabel='Longitude',ylabel='Latitude',title='Historical study catchments and actual returned model grids')
ax.grid(alpha=.15);ax.set_aspect('equal',adjustable='box')
ax=fig.add_subplot(gs[1,0]);d=discharge_table('koshi');ax.plot(d.date,d.river_discharge,label='GloFAS modeled grid',c='#1b7892',lw=2);ax.plot(d.date,d.reference_median,label='Seasonal reference median',c='#8092ae',ls='--');ax.plot(d.date,d.reference_p95,label='Seasonal p95',c='#ad7146',ls=':');ax.axvline(pd.Timestamp(get('discharge')['retrieval_date']),c='#888',ls='--',lw=1);import matplotlib.dates as md;ax.xaxis.set_major_locator(md.AutoDateLocator(minticks=4,maxticks=6));ax.xaxis.set_major_formatter(md.DateFormatter('%d %b'));ax.tick_params(axis='x',rotation=0,labelsize=8);ax.set_ylabel('m³/s');ax.set_title('Koshi: 2001–2020 reference comparison',fontsize=11);ax.legend(fontsize=7);ax.grid(alpha=.15)
ax=fig.add_subplot(gs[1,1]);b,m=viirs();w,s,e,n=m['bbox'];ax.imshow(Image.open(io.BytesIO(b)),extent=[w,e,s,n]);ax.set_title('NASA VIIRS rendered 3-day layer — requested '+m['requested_date'],fontsize=10);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.tick_params(labelsize=8)
fig.text(.08,.025,'Sources: HydroBASINS / RGI reference, Open-Meteo GloFAS, NASA GIBS VIIRS. Rendered image ≠ measured flood area.',fontsize=9,color='#596779')
fig.savefig(sys.argv[1],dpi=150,bbox_inches='tight')

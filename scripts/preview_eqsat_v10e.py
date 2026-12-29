import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10e import DATA,ROOT,catalog as c,science
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
d=c.local();p=json.loads((DATA/'latest/licsar_frames.json').read_text());regions=[r['id'] for r in d['regions'] if not r['id'].startswith('event-')]
f,ax=plt.subplots(1,2,figsize=(12,4.8),layout='constrained');f.suptitle('EQSAT-LIVE-V1.0E · Provider metadata and separate synthetic numerical check',fontweight='bold')
x=np.arange(len(regions));w=.25
for i,(key,label) in enumerate([('sentinel1_slc','Sentinel-1 SLC'),('nisar_gslc','NISAR GSLC'),('nisar_gunw','NISAR GUNW')]):
    ax[0].bar(x+(i-1)*w,[sum(len(q['rows']) for q in d['packets'] if q['region_id']==reg and q['source']==key) for reg in regions],width=w,label=label)
ax[0].set_xticks(x,['Karnataka','W Himalaya','C Himalaya','E Himalaya'],rotation=20);ax[0].set_ylabel('Returned records per bounded query');ax[0].set_title('Actual catalogue metadata · '+d['checked_utc'][:10]+'\n16-record limit per query');ax[0].legend(fontsize=8)
t,a,e=science.demo();delta,score,mask,info=science.screen(t,a,e)
im=ax[1].imshow(delta*1000,cmap='RdBu_r',vmin=-30,vmax=30);f.colorbar(im,ax=ax[1],label='Median relative change (mm)');ax[1].contour(mask,levels=[.5],colors='black',linewidths=.9);ax[1].set_title('SYNTHETIC change screening\nBlack outline: review mask (not an observation)')
f.savefig(ROOT/'EQSAT_LIVE_V1_0E_Verification_Preview.png',dpi=150)

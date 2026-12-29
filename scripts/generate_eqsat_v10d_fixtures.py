import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import h5py,numpy as np
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from live_engine.eqsat_v10d import ROOT,DATA,demo,exporters as ex,timeseries as ts
f=DATA/'fixtures';f.mkdir(parents=True,exist_ok=True);out=ROOT/'google_earth/eqsat_v10d';out.mkdir(parents=True,exist_ok=True)
c,pairs,z,q=demo.network();p=f/'SYNTHETIC_MintPy_timeseries.h5'
with h5py.File(p,'w') as h:
    h.attrs.update({'UNIT':'m','X_UNIT':'degrees','Y_UNIT':'degrees','EPSG':'4326','X_FIRST':str(c.x[0]-(c.x[1]-c.x[0])/2),'Y_FIRST':str(c.y[0]-(c.y[1]-c.y[0])/2),'X_STEP':str(c.x[1]-c.x[0]),'Y_STEP':str(c.y[1]-c.y[0]),'DISCLAIMER':'SYNTHETIC fictional data'})
    h['date']=np.array([x.replace('-','') for x in c.dates],dtype='S8');h['timeseries']=-c.values.astype('float32')
np.savez_compressed(f/'SYNTHETIC_SBAS_stack.npz',dates=np.array(c.dates),pairs=np.array(pairs),delta_m=z,coherence=q,x=c.x,y=c.y)
a,phase=demo.scatterers();np.savez_compressed(f/'SYNTHETIC_PS_candidates.npz',amplitude=a,phase_residual=phase)
# Small actual-format illustrative LiCSAR chronological pair TIFFs (not provider files).
m={'confirmed_same_grid_frame_sign_reference_components':True,'source':'SYNTHETIC LiCSAR-format inputs — not satellite observations','wavelength_m':.0555,'phase_to_away_sign':1,'coherence_scale':255,'zero_phase_nodata':False,'reference_pixel':[0,0],'pairs':[]}
dx=c.x[1]-c.x[0];dy=c.y[0]-c.y[1];tr=from_origin(c.x[0]-dx/2,c.y[0]+dy/2,dx,dy)
# 6 consecutive pairs for a seven-epoch demonstration
for idx,(earlier,later) in enumerate(pairs):
    if c.dates.index(later)-c.dates.index(earlier)!=1 or c.dates.index(earlier)>5:continue
    name=earlier.replace('-','')+'_'+later.replace('-','')
    paths=[]
    for suffix,a,dtype in [('geo.unw.tif',z[idx]*4*np.pi/.0555,'float32'),('geo.cc.tif',np.round(q[idx]*255),'uint8')]:
        file=f/('SYNTHETIC_'+name+'.'+suffix)
        with MemoryFile() as mem:
            with mem.open(driver='GTiff',height=a.shape[0],width=a.shape[1],count=1,dtype=dtype,crs='EPSG:4326',transform=tr) as ds:
                ds.write(a.astype(dtype),1);ds.update_tags(SOURCE='SYNTHETIC — no satellite observations')
            file.write_bytes(mem.read())
        paths.append(file.name)
    m['pairs'].append({'earlier':earlier,'later':later,'phase':paths[0],'coherence':paths[1]})
(f/'SYNTHETIC_LiCSAR_manifest.json').write_text(json.dumps(m,indent=2))
manifest=[]
for region in demo.REGIONS:
    c=demo.make(region);v,se,n=ts.velocity_map(c.dates,c.values)
    file=out/('SYNTHETIC_'+region+'_velocity.kmz');file.write_bytes(ex.kmz(c,v))
    manifest.append({'file':str(file.relative_to(ROOT)),'region':region,'source':c.source,'data_class':'SYNTHETIC','first_date':c.dates[0],'last_date':c.dates[-1],'kind':'velocity'})
(DATA/'archive_manifest.json').write_text(json.dumps(manifest,indent=2))
if '--preview' in sys.argv:
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    c,pairs,z,q=demo.network();u,qa=ts.invert(c.dates,pairs,z,q);v,se,n=ts.velocity_map(c.dates,u);a,ph=demo.scatterers();da,co,sel=ts.candidate_metrics(a,ph)
    fig,axs=plt.subplots(2,3,figsize=(13,8),layout='constrained');fig.suptitle('EQSAT-LIVE-V1.0D · SYNTHETIC time-series verification (not satellite observations)',fontsize=14,fontweight='bold')
    panels=[('Amplitude dispersion',da,'viridis','ratio'),('Phase stability',co,'viridis','0–1'),('PS candidate mask',sel,'gray','flag'),('Time-series LOS velocity',v*1000,'RdBu_r','mm/year'),('Network residual RMS',qa['residual_rms_m']*1000,'magma','mm')]
    for ax,(title,data,cm,unit) in zip(axs.ravel(),panels):
        im=ax.imshow(data,cmap=cm);ax.set_title(title);fig.colorbar(im,ax=ax,shrink=.8,label=unit)
    axs[1,2].plot(c.dates,u[:,17,23]*1000,'o-',ms=3);axs[1,2].set_title('Relative LOS pixel time series');axs[1,2].set_ylabel('mm');axs[1,2].set_xticks([c.dates[k] for k in (0,5,10,15,21)]);axs[1,2].tick_params(axis='x',rotation=35)
    fig.savefig(ROOT/'EQSAT_LIVE_V1_0D_Synthetic_Verification.png',dpi=130)
print('Generated synthetic fixtures and six regional KMZ files.')

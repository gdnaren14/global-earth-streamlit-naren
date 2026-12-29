import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,h5py
from live_engine.eqsat_v10c import DATA,ROOT,demo
from live_engine.eqsat_v10b import exports
f=DATA/'fixtures';f.mkdir(parents=True,exist_ok=True);out=ROOT/'google_earth/eqsat_v10c';out.mkdir(parents=True,exist_ok=True)
a=demo.prepared();np.savez_compressed(f/'SYNTHETIC_PREPARED_PAIR.npz',**a)
manifest={'prepared_confirmed':True,'common_grid_confirmed':True,'source':'SYNTHETIC prepared radar pair; no satellite measurements','acquisition_dates':['synthetic before','synthetic after'],'epsg':32643,'wavelength_m':.0555,'phase_to_los_sign':1,'reference_pixel':[10,10],'corrections':[{'type':k,'array':v,'already_applied':False,'sign_subtracted':1} for k,v in [('topographic','topo'),('tropospheric','tropo'),('ionospheric','iono')]]}
(f/'SYNTHETIC_MANIFEST.json').write_text(json.dumps(manifest,indent=2))
g,l,m,p,c=demo.result()
with h5py.File(f/'SYNTHETIC_IONO_GUNW.h5','w') as h:
    h.attrs['disclaimer']='SYNTHETIC training fixture; no actual satellite data'
    q=h.create_group('science/LSAR/GUNW/grids/frequencyA');q['centerFrequency']=299792458/.24
    r=q.create_group('unwrappedInterferogram');r['xCoordinates']=a['x'];r['yCoordinates']=a['y'];r['projection']=32643;r['mask']=np.full(g.phase.shape,11,dtype='uint32')
    q=r.create_group('HH');q['unwrappedPhase']=a['truth']+a['iono'];q['coherenceMagnitude']=np.full(g.phase.shape,.95);q['connectedComponents']=np.ones(g.phase.shape,dtype='int32');q['ionospherePhaseScreen']=a['iono'];sig=np.full(g.phase.shape,.2);sig[:5,:]=2.;q['ionospherePhaseScreenUncertainty']=sig
(out/'SYNTHETIC_corrected_LOS.kmz').write_bytes(exports.kmz(g,l,m,80))
(f/'SYNTHETIC_corrected_LOS.tif').write_bytes(exports.geotiff(g,l,m));(f/'SYNTHETIC_provenance.json').write_text(json.dumps(m,indent=2))
if '--preview' in sys.argv:
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(2,3,figsize=(13,8),layout='constrained')
    fig.suptitle('EQSAT-LIVE-V1.0C | Synthetic verification — NOT observed earthquake deformation',fontsize=14,fontweight='bold')
    for ax,(title,v,cm,unit) in zip(axs.ravel(),[('Shifted secondary amplitude',abs(a['secondary']),'viridis','amplitude'),('Wrapped phase before corrections',p,'twilight','radians'),('Coherence',g.coherence,'viridis','0–1'),('Corrected wrapped phase',c,'twilight','radians'),('Quality-guided unwrapped phase',g.phase,'viridis','radians'),('Relative LOS from reference pixel',l*1000,'RdBu_r','mm')]):
        im=ax.imshow(v,cmap=cm);ax.set_title(title);ax.set_xlabel('Column');ax.set_ylabel('Row');fig.colorbar(im,ax=ax,shrink=.8,label=unit)
    fig.savefig(ROOT/'EQSAT_LIVE_V1_0C_Synthetic_Verification.png',dpi=130)
print('Generated synthetic fixtures and Google Earth overlay.')

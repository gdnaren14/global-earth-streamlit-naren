"""Explicit correction of a user-confirmed NISAR GUNW ionosphere screen."""
import numpy as np
from dataclasses import replace
from .interferometry import remove_phase,MAX_PIXELS
from live_engine.eqsat_v10b.products import read_gunw,_hard

def ionosphere(file,path,window,sign,max_sigma_rad=1.,already_applied=False):
    import h5py
    if already_applied:raise ValueError('Correction has already been applied')
    if sign not in (-1,1) or not np.isfinite(max_sigma_rad) or max_sigma_rad<=0:raise ValueError('Verify correction sign and uncertainty limit')
    r0,r1,c0,c1=window
    if (r1-r0)*(c1-c0)>MAX_PIXELS:raise ValueError('Subset exceeds limit')
    grid=read_gunw(file,path,window=window)
    parent=path.rsplit('/',1)[0];sl=np.s_[r0:r1,c0:c1]
    with h5py.File(file,'r') as f:
        shape=_hard(f,path).shape;arr=[]
        for name in ('ionospherePhaseScreen','ionospherePhaseScreenUncertainty'):
            ds=_hard(f,parent+'/'+name)
            if ds.shape!=shape or not np.issubdtype(ds.dtype,np.number) or np.issubdtype(ds.dtype,np.complexfloating):raise ValueError('Screen grid or type mismatch')
            a=np.asarray(ds[sl],float)
            for key in ('_FillValue','missing_value'):
                if key in ds.attrs and np.asarray(ds.attrs[key]).size==1:a[a==float(np.asarray(ds.attrs[key]).item())]=np.nan
            arr.append(a)
    screen,sigma=arr
    good=np.isfinite(screen)&np.isfinite(sigma)&(sigma>=0)&(sigma<=max_sigma_rad)
    corrected=remove_phase(grid.phase,[('ionospheric',np.where(good,screen,np.nan),False,sign)])
    return replace(grid,phase=corrected,components=np.where(good,grid.components,0)),screen,sigma,{'correction':'ionosphere only','sign_subtracted':sign,'maximum_sigma_rad':max_sigma_rad,'screen_valid_pixels':int(good.sum()),'source':grid.source,'warning':'Analyst-confirmed units, sign and unapplied status required. No automatic correction of other effects.'}

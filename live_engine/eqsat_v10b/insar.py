"""Bounded unwrapped-phase processing. No raw SLC interferogram generation."""
from dataclasses import dataclass
import numpy as np
import math
C=299792458.0
MAX_PIXELS=4_000_000
MAX_DIM=12000
@dataclass
class Grid:
    phase: np.ndarray
    coherence: np.ndarray
    components: np.ndarray
    x: np.ndarray
    y: np.ndarray
    epsg: int
    wavelength: float|None=None
    source: str='User-supplied product'

def validate(grid):
    p,c,k,x,y=map(np.asarray,(grid.phase,grid.coherence,grid.components,grid.x,grid.y))
    if p.ndim!=2 or min(p.shape)<2 or p.size>MAX_PIXELS or max(p.shape)>MAX_DIM or c.shape!=p.shape or k.shape!=p.shape:
        raise ValueError('phase, coherence and connected components must share a bounded 2D grid')
    if x.ndim!=1 or y.ndim!=1 or (len(y),len(x))!=p.shape:raise ValueError('Coordinate shape mismatch')
    for v in (x,y):
        dv=np.diff(v)
        if not np.isfinite(v).all() or not np.isfinite(dv).all() or dv[0]==0 or not np.allclose(dv,dv[0],rtol=1e-5,atol=1e-8):raise ValueError('Only regular monotonic coordinate axes supported')
    if not np.isfinite(c).any() or np.any((c[np.isfinite(c)]<0)|(c[np.isfinite(c)]>1)):raise ValueError('Coherence must be normalized 0–1')
    if not np.issubdtype(k.dtype,np.integer) or np.any(k<0):raise ValueError('Connected components must be nonnegative integer labels (0 means invalid)')
    if not isinstance(grid.epsg,(int,np.integer)) or grid.epsg<=0:raise ValueError('EPSG is required')
    if grid.wavelength is not None and not 0.01<=grid.wavelength<=1.0:raise ValueError('Invalid wavelength in metres')
    return grid

def wavelength(frequency_hz):
    f=float(frequency_hz)
    if not math.isfinite(f) or not 3e8<=f<=3e10:raise ValueError('Frequency outside supported SAR range')
    return C/f

def valid_mask(grid,threshold):
    validate(grid)
    if not 0<=threshold<=1:raise ValueError('Threshold must be 0–1')
    return np.isfinite(grid.phase)&np.isfinite(grid.coherence)&(grid.coherence>=threshold)&(grid.components>0)

def displacement(grid,threshold,reference,lam,sign,radius=2):
    """Relative LOS value in metres; sign is explicit product convention; 0 component invalid."""
    mask=valid_mask(grid,threshold)
    r,c=reference
    if not (isinstance(r,(int,np.integer)) and isinstance(c,(int,np.integer)) and 0<=r<mask.shape[0] and 0<=c<mask.shape[1] and mask[r,c]):
        raise ValueError('Reference pixel is outside valid coherent connected component')
    if sign not in (-1,1) or not math.isfinite(lam) or not 0.01<=lam<=1:raise ValueError('Explicit phase-to-LOS sign and wavelength required')
    if not isinstance(radius,int) or not 0<=radius<=30:raise ValueError('Invalid reference patch radius')
    same=mask&(grid.components==grid.components[r,c])
    patch=(slice(max(r-radius,0),r+radius+1),slice(max(c-radius,0),c+radius+1))
    vals=grid.phase[patch][same[patch]]
    if not vals.size:raise ValueError('No reference samples')
    ref=float(np.median(vals))
    los=np.where(same,sign*lam/(4*np.pi)*(grid.phase.astype(float)-ref),np.nan)
    return los,{'threshold':float(threshold),'reference_row':int(r),'reference_col':int(c),'reference_phase_rad':ref,'reference_samples':int(vals.size),'component':int(grid.components[r,c]),'wavelength_m':float(lam),'phase_to_los_sign':int(sign),'positive_los_definition':'Increasing radar range (away from sensor), per analyst-verified convention','valid_pixels':int(same.sum()),'total_pixels':int(mask.size),'valid_fraction':float(same.mean())}

def quality(grid,threshold):
    mask=valid_mask(grid,threshold)
    return {'total_pixels':int(mask.size),'coherent_pixels':int(mask.sum()),'coherent_fraction':float(mask.mean()),'valid_components':int(len(np.unique(grid.components[mask]))),'median_coherence':float(np.median(grid.coherence[np.isfinite(grid.coherence)]))}

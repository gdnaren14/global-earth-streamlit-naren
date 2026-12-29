"""Bounded pixel-domain methods for prepared, compatible radar arrays.
Not a substitute for Sentinel TOPS geometric coregistration or SNAPHU."""
import heapq
import numpy as np
from scipy.ndimage import uniform_filter
MAX_PIXELS=262144

def raster(a,complex_required=False):
    a=np.asarray(a)
    if a.ndim!=2 or min(a.shape)<2 or a.size>MAX_PIXELS or not np.issubdtype(a.dtype,np.number):
        raise ValueError('Numeric 2D array of 2x2 to 262144 pixels required')
    if complex_required and not np.iscomplexobj(a):raise ValueError('Complex SLC samples required')
    if not complex_required and np.iscomplexobj(a):raise ValueError('Real-valued layer required')
    return a.astype(np.complex128 if complex_required else np.float64)

def wrap(a):return (np.asarray(a)+np.pi)%(2*np.pi)-np.pi

def translate(a,shift):
    """Shift rows/columns by integers, fill outside footprint with NaN, no circular wrap."""
    a=np.asarray(a)
    if len(shift)!=2 or any(not isinstance(v,(int,np.integer)) for v in shift):raise ValueError('Integer shift required')
    dr,dc=shift;h,w=a.shape
    if abs(dr)>=h or abs(dc)>=w:raise ValueError('No overlapping pixels')
    out=np.full(a.shape,np.nan+1j*np.nan if np.iscomplexobj(a) else np.nan,dtype=np.complex128 if np.iscomplexobj(a) else float)
    sr,sc=slice(max(0,-dr),min(h,h-dr)),slice(max(0,-dc),min(w,w-dc))
    tr,tc=slice(max(0,dr),min(h,h+dr)),slice(max(0,dc),min(w,w+dc))
    out[tr,tc]=a[sr,sc]
    return out

def integer_registration(reference,secondary,max_shift=8):
    """Brute force normalized amplitude correlation, known bounded integer offsets.
    Returns shift applied to secondary. No orbit, subpixel, burst or ESD processing."""
    a,b=raster(reference,True),raster(secondary,True)
    if a.shape!=b.shape or not isinstance(max_shift,int) or not 0<=max_shift<=12 or max_shift>=min(a.shape)//2:
        raise ValueError('Matching arrays and bounded small search required')
    aa=np.abs(a);bb=np.abs(b)
    if np.nanstd(aa)<1e-12 or np.nanstd(bb)<1e-12:raise ValueError('Amplitude texture insufficient')
    rows=[];h,w=a.shape
    for dr in range(-max_shift,max_shift+1):
      for dc in range(-max_shift,max_shift+1):
        sr,sc=slice(max(0,-dr),min(h,h-dr)),slice(max(0,-dc),min(w,w-dc))
        tr,tc=slice(max(0,dr),min(h,h+dr)),slice(max(0,dc),min(w,w+dc))
        x=aa[tr,tc];y=bb[sr,sc];m=np.isfinite(x)&np.isfinite(y)
        if m.sum()<max(16,a.size*.5):continue
        u=x[m];v=y[m];u=u-u.mean();v=v-v.mean();den=np.sqrt((u*u).sum()*(v*v).sum())
        if den>0:rows.append((float((u*v).sum()/den),dr,dc,int(m.sum())))
    if not rows:raise ValueError('No textured overlap')
    rows.sort(reverse=True);best=rows[0];margin=best[0]-rows[1][0] if len(rows)>1 else 0
    return {'row_shift':best[1],'col_shift':best[2],'correlation':best[0],'runner_up_margin':margin,'overlap':best[3],
            'ambiguous':best[0]<.5 or (len(rows)>1 and margin<.01)}

def form_interferogram(reference,secondary,window=5,min_fraction=.6):
    """Reference * conjugate(secondary); phase convention not physical LOS sign."""
    a,b=raster(reference,True),raster(secondary,True)
    if a.shape!=b.shape or not isinstance(window,int) or window<3 or window>31 or window%2!=1 or not 0<min_fraction<=1:raise ValueError('Matched arrays, odd window 3–31 and valid support required')
    m=np.isfinite(a)&np.isfinite(b)&(np.abs(a)>0)&(np.abs(b)>0)
    aa=np.where(m,a,0);bb=np.where(m,b,0)
    cross=aa*np.conj(bb);f=lambda z:uniform_filter(z,size=window,mode='constant',cval=0)
    num=f(cross.real)+1j*f(cross.imag);den=np.sqrt(f(abs(aa)**2)*f(abs(bb)**2));support=f(m.astype(float))
    valid=m&(support>=min_fraction)&(den>1e-20)
    coh=np.full(a.shape,np.nan);coh[valid]=np.clip(abs(num[valid])/den[valid],0,1)
    return np.where(valid,np.angle(cross),np.nan),coh,valid

def  remove_phase(phase,corrections,wrapped=False):
    """Subtract explicitly verified additive phase screens, radians. Missing is invalid, never zero-filled."""
    p=raster(phase).copy()
    if not corrections:raise ValueError('Supply at least one correction screen')
    seen=set()
    for name,screen,already_applied,sign in corrections:
        if name in seen or already_applied or sign not in (-1,1):raise ValueError('Duplicate/applied correction or unknown sign')
        if name not in ('topographic','tropospheric','ionospheric','orbital','other'):raise ValueError('Unknown correction category')
        seen.add(name);s=raster(screen)
        if s.shape!=p.shape:raise ValueError('Correction grid mismatch')
        p=p-sign*s
    return wrap(p) if wrapped else p

def unwrap_quality(phase,coherence,threshold=.35):
    """Quality-priority flood over 4-connected samples. No global minimum-cost flow.
    Valid for local phase steps < pi; independent components have arbitrary offsets."""
    p=raster(phase);q=raster(coherence)
    if p.shape!=q.shape or not 0<=threshold<=1 or np.any((q[np.isfinite(q)]<0)|(q[np.isfinite(q)]>1)):
        raise ValueError('Matching normalized coherence required')
    if np.any(abs(p[np.isfinite(p)])>np.pi+1e-6):raise ValueError('Expected wrapped phase [-pi,pi]')
    valid=np.isfinite(p)&np.isfinite(q)&(q>=threshold)
    if not valid.any():raise ValueError('No valid unwrapping samples')
    h,w=p.shape;u=np.full(p.shape,np.nan);labels=np.zeros(p.shape,dtype=np.int32);label=0
    def neighbors(r,c):
        for rr,cc in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
            if 0<=rr<h and 0<=cc<w and valid[rr,cc]:yield rr,cc
    for k in np.argsort(np.where(valid,q,-np.inf).ravel())[::-1]:
        r,c=divmod(int(k),w)
        if not valid[r,c]:break
        if labels[r,c]:continue
        label+=1;labels[r,c]=label;u[r,c]=p[r,c];queue=[]
        def push(r,c):
            for rr,cc in neighbors(r,c):
                if not labels[rr,cc]:heapq.heappush(queue,(-min(q[r,c],q[rr,cc]),r,c,rr,cc))
        push(r,c)
        while queue:
            _,r,c,rr,cc=heapq.heappop(queue)
            if labels[rr,cc]:continue
            labels[rr,cc]=label;u[rr,cc]=u[r,c]+float(wrap(p[rr,cc]-p[r,c]));push(rr,cc)
    # Neighbor inconsistencies flag residue/branch ambiguities, not undetectable cycle alias.
    bad=total=0
    for axis in (0,1):
        dp=np.diff(p,axis=axis);du=np.diff(u,axis=axis);validedge=np.isfinite(du)&np.isfinite(dp)
        total+=int(validedge.sum());bad+=int(np.sum(validedge&(abs(du-wrap(dp))>1e-5)))
    return u,labels,{'valid_pixels':int(valid.sum()),'components':label,'edge_inconsistencies':bad,'valid_edges':total,'warning':'Local unwrapping, not SNAPHU; unresolved phase alias may remain'}

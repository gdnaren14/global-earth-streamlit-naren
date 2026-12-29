"""Bounded, connected-network weighted inversion and per-pixel descriptive fitting."""
from datetime import date
import numpy as np
MAX_ELEMENTS=2_000_000
MAX_EPOCHS=80
MAX_PAIRS=240

def dates(d):
    a=[date.fromisoformat(str(x)) for x in d]
    if not 2<=len(a)<=MAX_EPOCHS or any(x>=y for x,y in zip(a,a[1:])):raise ValueError('Need 2–80 unique, increasing ISO dates')
    return a

def years(d):
    a=dates(d);return np.array([(v-a[0]).days/365.25 for v in a])

def design(d,pairs,max_days=None):
    dt=dates(d);idx={str(x):i for i,x in enumerate(dt)}
    if not 1<=len(pairs)<=MAX_PAIRS or len(set(map(tuple,pairs)))!=len(pairs):raise ValueError('1–240 unique date pairs required')
    if max_days is not None and (not np.isfinite(max_days) or max_days<=0):raise ValueError('Positive temporal baseline required')
    A=np.zeros((len(pairs),len(dt)-1));keep=[]
    for k,(a,b) in enumerate(pairs):
        if a not in idx or b not in idx or idx[a]>=idx[b]:raise ValueError('Pair dates must exist and be chronological')
        i,j=idx[a],idx[b]
        if i:A[k,i-1]=-1
        A[k,j-1]=1
        keep.append(max_days is None or (dt[j]-dt[i]).days<=max_days)
    return A,np.array(keep)

def invert(d,pairs,delta_m,coherence,min_coherence=.4,max_days=None,reference=(0,0)):
    """Pair differences later minus earlier, metres, positive away. Coherence² is a heuristic weight, not variance."""
    A,keep=design(d,pairs,max_days);z=np.asarray(delta_m,float);q=np.asarray(coherence,float)
    if z.ndim!=3 or z.shape!=q.shape or z.shape[0]!=len(pairs) or z.size>MAX_ELEMENTS or min(z.shape[1:])<2:raise ValueError('Matching bounded pair×row×col arrays required')
    if not 0<=min_coherence<=1 or np.any((q[np.isfinite(q)]<0)|(q[np.isfinite(q)]>1)):raise ValueError('Coherence must be in [0,1]')
    r,c=reference
    if not isinstance(r,(int,np.integer)) or not isinstance(c,(int,np.integer)) or not 0<=r<z.shape[1] or not 0<=c<z.shape[2]:raise ValueError('Invalid reference pixel')
    m=np.isfinite(z)&np.isfinite(q)&(q>=min_coherence)&(q>0)&keep[:,None,None]
    goodref=m[:,r,c]
    if goodref.sum()<A.shape[1] or np.linalg.matrix_rank(A[goodref])<A.shape[1]:raise ValueError('Reference network disconnected after screening')
    zz=z-z[:,r,c,None,None];m &=goodref[:,None,None]
    n,h,w=z.shape;out=np.full((len(d),h,w),np.nan);rmse=np.full((h,w),np.nan);condition=np.full((h,w),np.nan);count=m.sum(axis=0)
    for i,j in zip(*np.where(count>=A.shape[1])):
        good=m[:,i,j];g=A[good];sw=q[good,i,j];Gw=g*sw[:,None];v=zz[good,i,j]
        if np.linalg.matrix_rank(Gw)<A.shape[1]:continue
        cond=np.linalg.cond(Gw)
        if not np.isfinite(cond) or cond>1e5:continue
        x=np.linalg.lstsq(Gw,v*sw,rcond=None)[0];out[:,i,j]=np.r_[0,x];rmse[i,j]=np.sqrt(np.mean((g@x-v)**2));condition[i,j]=cond
    return out,{'residual_rms_m':rmse,'condition':condition,'pair_count':count,'complete_pixels':int(np.isfinite(out[-1]).sum()),'reference':list(reference),'note':'Coherence-weighted network inversion; only connected pixels; no phase unwrapping, atmospheric correction or correlated covariance.'}

def candidate_metrics(amplitude,phase_residual,threshold_da=.25,threshold_stability=.75):
    """Simple candidate screening, not a full persistent scatterer InSAR processor."""
    a=np.asarray(amplitude,float);p=np.asarray(phase_residual,float)
    if a.ndim!=3 or a.shape!=p.shape or a.size>MAX_ELEMENTS or a.shape[0]<4 or not 0<threshold_da or not 0<=threshold_stability<=1:raise ValueError('Matching bounded stacks, ≥4 epochs, valid thresholds needed')
    if np.any(a[np.isfinite(a)]<0):raise ValueError('Amplitude cannot be negative')
    m=np.isfinite(a).all(axis=0)&np.isfinite(p).all(axis=0)
    avg=np.mean(np.where(m,a,0),axis=0);std=np.std(np.where(m,a,0),axis=0)
    da=np.divide(std,avg,out=np.full_like(avg,np.nan),where=m&(avg>0))
    coh=np.where(m,np.abs(np.mean(np.exp(1j*np.where(m,p,0)),axis=0)),np.nan)
    selected=m&(da<=threshold_da)&(coh>=threshold_stability)
    return da,coh,selected

def model(d,step_date=None,tau_days=None,seasonal=False):
    t=years(d);names=['intercept_m','velocity_m_year'];cols=[np.ones(len(t)),t]
    if seasonal:
        cols += [np.sin(2*np.pi*t),np.cos(2*np.pi*t)];names += ['annual_sin_m','annual_cos_m']
    if step_date:
        datestr=date.fromisoformat(str(step_date));dt=dates(d);days=np.array([(v-datestr).days for v in dt])
        if min((days<0).sum(),(days>=0).sum())<3:raise ValueError('At least three epochs before and after event required')
        cols.append((days>=0).astype(float));names.append('step_m')
        if tau_days is not None:
            if not np.isfinite(tau_days) or tau_days<=0:raise ValueError('Positive fixed relaxation time required')
            cols.append(np.log1p(np.maximum(days,0)/tau_days));names.append('log_relaxation_m')
    elif tau_days is not None:raise ValueError('Relaxation requires event date')
    return np.column_stack(cols),names

def series_fit(d,values,sigma=None,step_date=None,tau_days=None,seasonal=False):
    A,names=model(d,step_date,tau_days,seasonal);y=np.asarray(values,float)
    if y.shape!=(len(d),):raise ValueError('Series length mismatch')
    if sigma is None:s=np.ones(len(d));known=False
    else:
        s=np.asarray(sigma,float);known=True
        if s.shape!=y.shape or np.any(s[np.isfinite(s)]<=0):raise ValueError('Positive sigma required')
    m=np.isfinite(y)&np.isfinite(s)&(s>0);X=A[m]/s[m,None]
    if m.sum()<=len(names) or np.linalg.matrix_rank(X)<len(names) or np.linalg.cond(X)>1e5:raise ValueError('Insufficient independent epochs or ill-conditioned model')
    if step_date:
        k=names.index('step_m')
        if min((A[m,k]==0).sum(),(A[m,k]==1).sum())<3:raise ValueError('Need ≥3 valid pre/post epochs')
    b=np.linalg.lstsq(X,y[m]/s[m],rcond=None)[0];pred=A@b;res=y[m]-pred[m];dof=int(m.sum()-len(names));var=float(np.sum((res/s[m])**2)/dof)
    cov=np.linalg.inv(X.T@X)*(1 if known else var)
    return {'coefficients':dict(zip(names,map(float,b))),'sigma':dict(zip(names,map(float,np.sqrt(np.maximum(0,np.diag(cov)))))),'prediction_m':pred,'rms_m':float(np.sqrt(np.mean(res**2))),'dof':dof,'conditional_uncertainty':'Independent residual model; temporal/reference/atmospheric covariance not included'}

def velocity_map(d,stack,min_epochs=5):
    t=years(d);a=np.asarray(stack,float)
    if a.ndim!=3 or a.shape[0]!=len(d) or a.size>MAX_ELEMENTS or not 3<=min_epochs<=len(d):raise ValueError('Bounded epoch stack required')
    m=np.isfinite(a);n=m.sum(axis=0);safe=np.where(m,a,0);tt=t[:,None,None]
    sx=(tt*m).sum(0);sy=safe.sum(0);sxx=(tt*tt*m).sum(0);sxy=(tt*safe).sum(0)
    den=n*sxx-sx*sx;ok=(n>=min_epochs)&(den>1e-12)
    slope=np.divide(n*sxy-sx*sy,den,out=np.full_like(sy,np.nan),where=ok)
    intercept=np.divide(sy-slope*sx,n,out=np.full_like(sy,np.nan),where=ok)
    rss=np.sum(np.where(m,(a-intercept-tt*slope)**2,0),axis=0)
    stderr=np.sqrt(np.divide(rss*n,den*np.maximum(n-2,1),out=np.full_like(sy,np.nan),where=ok))
    return slope,stderr,n

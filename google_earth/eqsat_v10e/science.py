"""Collocated GNSS/LOS fusion and descriptive robust change screening."""
import numpy as np
from datetime import date

def look(incidence,azimuth):
    """Unit vector for positive away; azimuth clockwise from north, ground to sensor."""
    if not np.isfinite([incidence,azimuth]).all() or not 0<incidence<90 or not 0<=azimuth<360:raise ValueError('Invalid look geometry')
    i,a=np.deg2rad([incidence,azimuth]);return -np.array([np.sin(i)*np.sin(a),np.sin(i)*np.cos(a),np.cos(i)])
def fuse(gnss,cov,los,look_vectors,sigma):
    g=np.asarray(gnss,float);C=np.asarray(cov,float);d=np.asarray(los,float);A=np.asarray(look_vectors,float);s=np.asarray(sigma,float)
    if g.shape!=(3,) or C.shape!=(3,3) or d.ndim!=1 or not 1<=len(d)<=25 or A.shape!=(len(d),3) or s.shape!=d.shape:raise ValueError('Invalid fusion shapes')
    if not np.isfinite(np.r_[g,C.ravel(),d,A.ravel(),s]).all() or not np.allclose(C,C.T,atol=1e-12) or np.any(s<=0) or not np.allclose(np.linalg.norm(A,axis=1),1,atol=1e-6):raise ValueError('Positive uncertainty, symmetric covariance and unit look vectors required')
    try:L=np.linalg.cholesky(C)
    except np.linalg.LinAlgError:raise ValueError('GNSS covariance must be positive definite')
    B=np.vstack((np.linalg.solve(L,np.eye(3)),A/s[:,None]));y=np.r_[np.linalg.solve(L,g),d/s]
    if np.linalg.cond(B)>1e6:raise ValueError('Ill-conditioned fusion')
    v=np.linalg.lstsq(B,y,rcond=None)[0];cv=np.linalg.inv(B.T@B);res=d-A@v
    return {'enu_m':dict(zip(('east','north','up'),map(float,v))),'sigma_m':dict(zip(('east','north','up'),map(float,np.sqrt(np.diag(cv))))),'covariance_m2':cv.tolist(),'LOS_residual_m':res.tolist(),'weighted_residual_sum_squares':float(np.sum((B@v-y)**2)),'dof':len(d),'warning':'Conditional independent-error model. Requires same point, spatial reference, time interval, sign and reference frame; no regional interpolation or cause attribution.'}
def screen(dates,stack,change_date,minimum_m=.01,ratio=3.,noise_floor_m=.002):
    a=np.asarray(stack,float);dt=[date.fromisoformat(str(x)) for x in dates];ev=date.fromisoformat(str(change_date))
    if a.ndim!=3 or a.shape[0]!=len(dt) or a.size>2_000_000 or any(x>=y for x,y in zip(dt,dt[1:])):raise ValueError('Bounded chronological stack required')
    if not np.isfinite([minimum_m,ratio,noise_floor_m]).all() or min(minimum_m,ratio,noise_floor_m)<=0:raise ValueError('Positive screening thresholds required')
    pre=np.array([x<ev for x in dt])
    if min(pre.sum(),(~pre).sum())<3:raise ValueError('At least three pre/post epochs needed')
    from warnings import catch_warnings,simplefilter
    with catch_warnings():
        simplefilter('ignore',RuntimeWarning)
        b=np.nanmedian(np.where(np.isfinite(a[pre]),a[pre],np.nan),axis=0);p=np.nanmedian(np.where(np.isfinite(a[~pre]),a[~pre],np.nan),axis=0)
        mad=1.4826*np.nanmedian(abs(np.where(np.isfinite(a[pre]),a[pre],np.nan)-b),axis=0)
    npre=np.isfinite(a[pre]).sum(0);npost=np.isfinite(a[~pre]).sum(0);valid=(npre>=3)&(npost>=3)&np.isfinite(b)&np.isfinite(p)&np.isfinite(mad)
    delta=np.where(valid,p-b,np.nan);scale=np.maximum(mad,noise_floor_m);score=np.where(valid,abs(delta)/scale,np.nan)
    flag=valid&(abs(delta)>=minimum_m)&(score>=ratio)
    return delta,score,flag,{'valid_pixels':int(valid.sum()),'review_pixels':int(flag.sum()),'pre_epochs':int(pre.sum()),'post_epochs':int((~pre).sum()),'note':'Median contrast / baseline MAD heuristic; trends, atmosphere, reference changes and autocorrelation can dominate. Not a statistical detection or earthquake prediction.'}
def demo():
    from datetime import timedelta
    dt=[str(date(2025,1,1)+timedelta(days=18*i)) for i in range(16)];rng=np.random.default_rng(208)
    a=rng.normal(0,.001,(16,30,40));a[8:,10:20,15:25]+=.025
    return dt,a,dt[8]

"""Weighted descriptive trend and optional step; no causation inference."""
from datetime import date
import numpy as np
def fit(dates,values,sigma,event=None):
    dt=[date.fromisoformat(str(d)) for d in dates]
    y=np.asarray(values,float);s=np.asarray(sigma,float)
    if not 3<=len(dt)<=5000 or y.shape!=(len(dt),) or s.shape!=y.shape or len(set(dt))!=len(dt) or not np.isfinite(np.r_[y,s]).all() or (s<=0).any():raise ValueError('Unique dates, finite LOS and positive uncertainties required')
    order=np.argsort(dt);dt=[dt[i] for i in order];y=y[order];s=s[order]
    t=np.array([(d-dt[0]).days/365.25 for d in dt]);A=np.column_stack([np.ones(len(t)),t])
    names=['intercept_m','slope_m_year']
    if event:
        d=date.fromisoformat(str(event));after=np.array([x>=d for x in dt])
        if min(after.sum(),(~after).sum())<3:raise ValueError('At least three epochs on each side required')
        A=np.column_stack([A,after]);names.append('step_m')
    Aw=A/s[:,None]
    if np.linalg.matrix_rank(Aw)<len(names) or np.linalg.cond(Aw)>1e6:raise ValueError('Ill-conditioned temporal sampling')
    beta=np.linalg.lstsq(Aw,y/s,rcond=None)[0];cov=np.linalg.inv(Aw.T@Aw);pred=A@beta
    return {'estimate':dict(zip(names,map(float,beta))),'sigma':dict(zip(names,map(float,np.sqrt(np.diag(cov))))),'dates':[str(d) for d in dt],'observed_m':y.tolist(),'fitted_m':pred.tolist(),'weighted_chi2':float(np.sum(((y-pred)/s)**2)),'dof':len(y)-len(names),'warning':'Descriptive fit assuming independent Gaussian errors; no earthquake attribution; secular, seasonal and atmospheric effects may remain.'}

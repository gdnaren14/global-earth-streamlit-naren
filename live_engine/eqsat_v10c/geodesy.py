"""Geometry-aware weighted inversion; all observations positive away from satellite, metres."""
import numpy as np

def look_vector(incidence_deg,azimuth_deg):
    """Ground-to-satellite azimuth clockwise from north; output range-increase row in ENU."""
    i,a=np.deg2rad([incidence_deg,azimuth_deg])
    if not np.isfinite([i,a]).all() or not 0<incidence_deg<90 or not 0<=azimuth_deg<360:raise ValueError('Valid incidence and ground-to-satellite azimuth required')
    return -np.array([np.sin(i)*np.sin(a),np.sin(i)*np.cos(a),np.cos(i)])

def invert(los,vectors,sigma,mode='ENU',north_m=None,north_sigma_m=None,max_condition=100):
    """Weighted least squares. EU mode requires explicit north prior with propagated common covariance."""
    d=np.asarray(los,float);A=np.asarray(vectors,float);s=np.asarray(sigma,float)
    if d.ndim!=1 or len(d)>50 or A.shape!=(len(d),3) or s.shape!=d.shape or not np.isfinite(np.r_[d,A.ravel(),s]).all() or np.any(s<=0) or not np.allclose(np.linalg.norm(A,axis=1),1,atol=1e-6):raise ValueError('Finite normalized LOS vectors and positive uncertainties required')
    if not np.isfinite(max_condition) or max_condition<=1:raise ValueError('Invalid condition limit')
    if mode=='EU':
        if north_m is None or north_sigma_m is None or not np.isfinite([north_m,north_sigma_m]).all() or north_sigma_m<0:raise ValueError('EU requires explicit north prior and uncertainty')
        y=d-A[:,1]*north_m;G=A[:,[0,2]]
        C=np.diag(s*s)+north_sigma_m**2*np.outer(A[:,1],A[:,1]);names=['east','up']
    elif mode=='ENU':
        y=d;G=A;C=np.diag(s*s);names=['east','north','up']
    else:raise ValueError('Unknown inversion mode')
    L=np.linalg.cholesky(C);Gw=np.linalg.solve(L,G);yw=np.linalg.solve(L,y)
    if len(y)<G.shape[1] or np.linalg.matrix_rank(Gw)<G.shape[1]:raise ValueError('Insufficient independent LOS observations (rank deficient)')
    cond=float(np.linalg.cond(Gw))
    if cond>max_condition:raise ValueError(f'Ill-conditioned geometry ({cond:.1f}); add independent observations')
    x=np.linalg.lstsq(Gw,yw,rcond=None)[0];cov=np.linalg.inv(Gw.T@Gw)
    pred=G@x+(A[:,1]*north_m if mode=='EU' else 0);res=d-pred;chi=float(np.linalg.norm(np.linalg.solve(L,res))**2)
    return {'mode':mode,'estimate_m':dict(zip(names,map(float,x))),'sigma_m':dict(zip(names,map(float,np.sqrt(np.diag(cov))))),'covariance_m2':cov.tolist(),'predicted_los_m':pred.tolist(),'residual_m':res.tolist(),'rank':int(np.linalg.matrix_rank(Gw)),'condition':cond,'chi_square':chi,'degrees_of_freedom':len(y)-G.shape[1],'north_prior_m':north_m if mode=='EU' else None,'north_prior_sigma_m':north_sigma_m if mode=='EU' else None,'warning':'Independent measurement errors except common north-prior term; geometry/reference/time alignment must be confirmed'}

def compare_gnss(enu_m,cov_m2,los_m,los_sigma_m,vector):
    """Project independent ENU to radar LOS and report discrepancy with stated covariance."""
    e=np.asarray(enu_m,float);C=np.asarray(cov_m2,float);a=np.asarray(vector,float)
    if e.shape!=(3,) or C.shape!=(3,3) or a.shape!=(3,) or not np.isfinite(np.r_[e,C.ravel(),a,los_m,los_sigma_m]).all() or not np.isclose(np.linalg.norm(a),1,atol=1e-6) or los_sigma_m<=0:raise ValueError('Invalid ENU/LOS inputs')
    if not np.allclose(C,C.T,rtol=1e-9,atol=1e-12) or np.min(np.linalg.eigvalsh(C))<-1e-12:raise ValueError('GNSS covariance must be symmetric positive semidefinite')
    pred=float(a@e);gs=float(np.sqrt(max(0,a@C@a)));diff=float(los_m-pred);combined=float(np.hypot(gs,los_sigma_m))
    return {'gnss_projected_los_m':pred,'gnss_projected_sigma_m':gs,'insar_los_m':float(los_m),'difference_m':diff,'combined_sigma_m':combined,'normalized_difference':diff/combined,'warning':'Requires common reference, epoch, site, sign and independent uncertainties; discrepancy is not proof of tectonic causation'}

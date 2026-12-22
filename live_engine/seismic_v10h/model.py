"""Homogeneous flat-local model, fixed depth and velocities; NOT operational location."""
import math,csv,io
import numpy as np
from scipy.optimize import least_squares
from live_engine.seismic_v10f.schema import sid
from live_engine.seismic_v10g.evidence import stamp,rows
R=6371.0088
PICK_COLUMNS=["station_id","lat","lon","phase","pick_utc","uncertainty_s"]

def finite(*xs):return all(math.isfinite(float(x)) for x in xs)
def parameters(depth,vp,vs):
    if not finite(depth,vp,vs) or not 0<=depth<=50 or not 2<=vp<=9 or not 1<=vs<vp:
        raise ValueError("Research bounds: depth 0–50 km, P 2–9 km/s, 1 <= S < P")
def travel(distance,depth,vp=6.,vs=3.5):
    parameters(depth,vp,vs)
    if not finite(distance) or not 0<=distance<=300:raise ValueError("Local distance 0–300 km")
    length=math.hypot(distance,depth)
    return dict(distance_km=distance,path_km=length,p_s=length/vp,s_s=length/vs,sp_s=length*(1/vs-1/vp))
def xy(lat,lon,lat0,lon0):
    if not finite(lat,lon,lat0,lon0) or not -60<=lat<=60 or not -180<=lon<=180 or not -60<=lat0<=60 or not -180<=lon0<=180:
        raise ValueError("Local coordinates outside supported lat/lon")
    return np.array([R*math.radians(lon-lon0)*math.cos(math.radians(lat0)),R*math.radians(lat-lat0)])
def latlon(east,north,lat0,lon0):
    return lat0+math.degrees(north/R),lon0+math.degrees(east/(R*math.cos(math.radians(lat0))))
def import_picks(raw):
    p=[]
    for r in rows(raw,PICK_COLUMNS):
        p.append(dict(station_id=sid(r["station_id"]),lat=float(r["lat"]),lon=float(r["lon"]),phase=r["phase"],
                      pick_epoch=stamp(r["pick_utc"]),uncertainty_s=float(r["uncertainty_s"])))
    validate_picks(p)
    return p
def validate_picks(p):
    if not 4<=len(p)<=100:raise ValueError("Require 4–100 manually reviewed arrival picks")
    stations={};seen=set();p_count=0
    for q in p:
        id=sid(q["station_id"]);phase=q["phase"];lat=float(q["lat"]);lon=float(q["lon"]);u=float(q["uncertainty_s"]);t=float(q["pick_epoch"])
        if phase not in ("P","S") or (id,phase) in seen:raise ValueError("Unique station/phase pick (P or S) required")
        if not finite(lat,lon,u,t) or not -60<=lat<=60 or not -180<=lon<=180 or not .005<=u<=10 or not 0<=t<=4102444800:
            raise ValueError("Invalid coordinate, pick time or declared uncertainty")
        if id in stations and stations[id]!=(lat,lon):raise ValueError("Inconsistent coordinates for station")
        stations[id]=(lat,lon);seen.add((id,phase));p_count+=phase=="P"
    if p_count<4 or len({(q["lat"],q["lon"]) for q in p if q["phase"]=="P"})<4:raise ValueError("Need at least four distinct P-pick station coordinates")
    by={(q["station_id"],q["phase"]):q["pick_epoch"] for q in p}
    for id in stations:
        if (id,"P") in by and (id,"S") in by and by[id,"S"]<=by[id,"P"]:raise ValueError("S pick must follow P at same station")
    if max(q["pick_epoch"] for q in p)-min(q["pick_epoch"] for q in p)>400:raise ValueError("Picks span exceeds local event model")
    return stations
def locate(p,depth=8.,vp=6.,vs=3.5):
    parameters(depth,vp,vs);stations=validate_picks(p)
    lat0,lon0=np.mean(list(stations.values()),axis=0)
    coords=np.array([xy(q["lat"],q["lon"],lat0,lon0) for q in p])
    unique=np.array([xy(*s,lat0,lon0) for s in set(stations.values())])
    if np.max(np.linalg.norm(unique,axis=1))>125:raise ValueError("Station radius must be <=125 km for local plane model")
    if np.linalg.svd(unique-unique.mean(axis=0),compute_uv=False)[-1]<.5:
        raise ValueError("Insufficient two-dimensional station geometry")
    t0=min(q["pick_epoch"] for q in p);obs=np.array([q["pick_epoch"]-t0 for q in p])
    unc=np.array([q["uncertainty_s"] for q in p]);vel=np.array([vp if q["phase"]=="P" else vs for q in p])
    def prediction(z):return z[2]+np.sqrt(np.sum((coords-z[:2])**2,axis=1)+depth**2)/vel
    def residual(z):return (prediction(z)-obs)/unc
    # Search multiple starting points in fixed +/-125 km box around station centroid.
    bounds=([-125,-125,-400],[125,125,0])
    fits=[]
    for x in (-50,0,50):
        for y in (-50,0,50):
            fit=least_squares(residual,[x,y,-20.],bounds=bounds,max_nfev=200)
            if fit.success and np.isfinite(fit.cost):fits.append(fit)
    if not fits:raise ValueError("Location model did not converge")
    f=min(fits,key=lambda z:z.cost);lat,lon=latlon(*f.x[:2],lat0,lon0)
    if not -60<=lat<=60 or not -180<=lon<=180:raise ValueError("Fit outside supported local coordinates")
    pred=prediction(f.x);err=obs-pred;sv=np.linalg.svd(f.jac,compute_uv=False)
    condition=float(sv[0]/sv[-1]) if sv[-1]>1e-12 else None
    ambiguous=any(other.cost<=f.cost+1 and np.linalg.norm(other.x[:2]-f.x[:2])>5 for other in fits)
    boundary=bool(np.any(np.isclose(np.abs(f.x[:2]),125,atol=.01)) or np.isclose(f.x[2],-400,atol=.01))
    review=bool(boundary or ambiguous or condition is None or condition>100 or np.sqrt(np.mean(err**2))>1)
    return dict(lat=float(lat),lon=float(lon),origin_epoch=float(t0+f.x[2]),fixed_depth_km=depth,vp=vp,vs=vs,rms_residual_s=float(np.sqrt(np.mean(err**2))),
                weighted_rms=float(np.sqrt(np.mean((err/unc)**2))),condition=condition,boundary=boundary,multi_start_ambiguity=ambiguous,
                review_required=review,station_count=len(stations),pick_count=len(p),
                residuals=[dict(station_id=q["station_id"],phase=q["phase"],observed_epoch=q["pick_epoch"],predicted_epoch=float(t0+v),residual_s=float(e),declared_uncertainty_s=q["uncertainty_s"]) for q,v,e in zip(p,pred,err)])
def local_magnitude(amplitude_mm,reference_mm,station_correction=0.):
    """A and A0 must share WA amplitude convention; reference supplied for same distance."""
    if not finite(amplitude_mm,reference_mm,station_correction) or amplitude_mm<=0 or reference_mm<=0 or abs(station_correction)>3:
        raise ValueError("Positive amplitude/reference and correction within +/-3")
    return math.log10(amplitude_mm)-math.log10(reference_mm)+station_correction

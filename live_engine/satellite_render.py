"""CPU-only orthographic projection; north-up geographic source with alpha masking."""
import io
import numpy as np
from PIL import Image
from .satellite_store import validate

def globe(raw,meta,lon=0.,lat=0.,size=600):
    validate(raw,meta)
    if not (-180<=lon<=180 and -90<=lat<=90 and 100<=size<=1200):raise ValueError("Invalid camera")
    arr=np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
    # Inverse orthographic: project visible hemisphere to geographic longitude/latitude.
    q=(np.arange(size)+.5-size/2)/(size/2)
    x,y=np.meshgrid(q,-q)
    rho2=x*x+y*y; visible=rho2<=1
    z=np.sqrt(np.maximum(0,1-rho2)); lat0=np.deg2rad(lat)
    phi=np.arcsin(np.clip(y*np.cos(lat0)+z*np.sin(lat0),-1,1))
    lam=np.deg2rad(lon)+np.arctan2(x,z*np.cos(lat0)-y*np.sin(lat0))
    u=np.floor(((np.rad2deg(lam)+180)%360)/360*arr.shape[1]).astype(int)
    v=np.clip(np.floor((90-np.rad2deg(phi))/180*arr.shape[0]).astype(int),0,arr.shape[0]-1)
    out=arr[v,u].copy()
    out[~visible]=[0,0,0,0]
    # Neutral globe beneath transparent pixels; never colour missing pixels as a retrieval.
    bg=np.zeros_like(out); bg[visible]=[19,32,45,255]
    base=Image.fromarray(bg,"RGBA");base.alpha_composite(Image.fromarray(out,"RGBA"))
    return base

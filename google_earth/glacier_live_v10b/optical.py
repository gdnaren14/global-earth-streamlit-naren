"""Quality-screened optical snow/ice candidates; never a glacier-change detector."""
import hashlib,json
import numpy as np
import pandas as pd
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import transform_geom
from . import ARCH

def verified(path,meta):
    m=json.loads(meta.read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest()!=m['sha256']:raise ValueError('Archive checksum mismatch')
    return m

def load(sensor='sentinel'):
    if sensor not in ('sentinel','landsat'):raise ValueError('Unsupported sensor')
    p=ARCH/f'{sensor}_pair.npz';m=verified(p,ARCH/f'{sensor}_pair.json')
    with np.load(p,allow_pickle=False) as f:a=dict(f)
    h,w=m['shape']
    if h*w>5_000_000 or len(a['x'])!=w or len(a['y'])!=h:raise ValueError('Invalid grid')
    for k,v in a.items():
        if k not in ('x','y') and v.shape!=(h,w):raise ValueError('Invalid band shape')
    return a,m

def classify(a,m,k,threshold=.4):
    if not 0<=threshold<=1 or k not in (0,1):raise ValueError('Bad threshold or index')
    sentinel=m['sensor']=='sentinel'
    def band(b):
        raw=a[f'{b}_{k}'];r=m['scenes'][k]['assets'][b]['raster']
        scale=r[0] if r else {'scale':.0000275,'offset':-.2,'nodata':0}
        offset=0 if sentinel and m['scenes'][k].get('boa_offset_applied') is True else scale.get('offset',0)
        out=raw.astype(np.float32)*scale.get('scale',.0001)+offset
        out[raw==scale.get('nodata',0)]=np.nan
        return out
    g,s,n=band('green'),band('swir16'),band('nir' if sentinel else 'nir08')
    valid=np.isfinite(g)&np.isfinite(s)&np.isfinite(n)&(g>=0)&(s>=0)&(n>=0)&(g<=1)&(s<=1)&(n<=1)&(g+s>1e-6)
    if sentinel:valid &= np.isin(a[f'scl_{k}'],[4,5,11])
    else:
        valid &= ((a[f'qa_pixel_{k}'].astype(np.uint16)&159)==0)&(a[f'qa_radsat_{k}']==0)
    nd=np.full(g.shape,np.nan,np.float32);np.divide(g-s,g+s,out=nd,where=valid)
    snow=valid&(nd>=threshold)&(g>=.1)&(n>=.1)
    return {'ndsi':nd,'valid':valid,'snow':snow}

def outlines(window):
    p=ARCH/'rgi62_subset.geojson';verified(p,ARCH/'rgi62_subset_metadata.json')
    return [f for f in json.loads(p.read_text())['features'] if window in f['properties']['windows']]

def refmask(m,window,glacier=None):
    h,w=m['shape'];features=[f for f in outlines(window) if glacier is None or f['properties']['id']==glacier]
    if not features:return np.zeros((h,w),bool)
    geom=[(transform_geom('EPSG:4326',m['crs'],f['geometry']),1) for f in features]
    return rasterize(geom,out_shape=(h,w),transform=from_bounds(*m['bounds'],w,h),all_touched=False,dtype='uint8').astype(bool)

def compare(a,b,mask,pixel):
    common=a['valid']&b['valid']&mask
    x=a['snow']&common;y=b['snow']&common;scale=pixel**2/1e6
    return {'reference_pixels':int(mask.sum()),'common_valid_pixels':int(common.sum()),'valid_fraction':float(common.sum()/mask.sum()) if mask.any() else None,'first_candidate_km2':float(x.sum()*scale),'second_candidate_km2':float(y.sum()*scale),'candidate_delta_km2':float((int(y.sum())-int(x.sum()))*scale),'gain_pixels':int((y&~x).sum()),'loss_pixels':int((x&~y).sum())}

def dem():
    p=ARCH/'dem_on_sentinel.npz';m=verified(p,ARCH/'dem_metadata.json')
    with np.load(p,allow_pickle=False) as f:return f['elevation'],m

def snowline(r,elevation,mask,step=100,minimum=25):
    if not 25<=step<=500 or minimum<1:raise ValueError('Invalid bins')
    v=r['valid']&mask&np.isfinite(elevation);e=elevation[v];snow=r['snow'][v]
    if not len(e):return pd.DataFrame(columns=['low_m','high_m','valid_pixels','snow_fraction']),None
    edges=np.arange(np.floor(e.min()/step)*step,np.floor(e.max()/step)*step+2*step,step)
    ix=np.clip(np.searchsorted(edges,e,side='right')-1,0,len(edges)-2)
    n=np.bincount(ix,minlength=len(edges)-1);s=np.bincount(ix,weights=snow,minlength=len(n))
    frac=np.divide(s,n,out=np.full(len(n),np.nan),where=n>=minimum)
    df=pd.DataFrame({'low_m':edges[:-1],'high_m':edges[1:],'valid_pixels':n,'snow_fraction':frac})
    hits=np.where((frac[:-1]<.5)&(frac[1:]>=.5))[0]
    proxy=float(edges[hits[0]+1]) if len(hits)==1 else None
    return df,proxy

def velocity_mask(stride=4,max_error=200,glacier=None):
    from live_engine.glacier_live_v10a import velocity
    p,meta=velocity.bundled();d=velocity.read(p,stride,max_error)
    x,y=d['x'],d['y'];dx=float(np.median(np.diff(x)));dy=float(-np.median(np.diff(y)))
    m={'shape':d['valid'].shape,'bounds':[x[0]-dx/2,y[-1]-dy/2,x[-1]+dx/2,y[0]+dy/2],'crs':f"EPSG:{d['epsg']}"}
    mask=refmask(m,'velocity',glacier);valid=d['valid']&mask
    return d,mask,valid,meta

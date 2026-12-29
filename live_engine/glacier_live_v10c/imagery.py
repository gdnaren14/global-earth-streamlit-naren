"""Bounded optical and SAR surface-water candidates, not surveyed lake extents."""
import json,hashlib
import numpy as np
from scipy import ndimage
from shapely.geometry import shape,mapping
from rasterio.warp import transform_geom
from rasterio.features import rasterize,shapes
from rasterio.transform import from_bounds
from . import ARCH

def checked(path,meta):
 m=json.loads(meta.read_text())
 if hashlib.sha256(path.read_bytes()).hexdigest()!=m['sha256']:raise ValueError('Archive checksum mismatch')
 return m

def load(kind):
 if kind not in ('optical','sar','dem'):raise ValueError('Unknown asset')
 p=ARCH/f'imja_{kind}.npz';m=checked(p,p.with_suffix('.json'))
 with np.load(p,allow_pickle=False) as f:a=dict(f)
 h,w=m['shape']
 if h*w>2_000_000 or a['x'].shape!=(w,) or a['y'].shape!=(h,):raise ValueError('Invalid grid')
 for k,v in a.items():
  if k not in ('x','y') and v.shape!=(h,w):raise ValueError('Invalid array')
 return a,m

def reference():
 p=ARCH/'imja_reference.geojson';checked(p,ARCH/'imja_reference.json')
 return json.loads(p.read_text())['features'][0]

def masks(m,buffer_m=500):
 if not np.isfinite(buffer_m) or not 0<=buffer_m<=1000:raise ValueError('Invalid search buffer')
 g=shape(transform_geom('EPSG:4326',m['crs'],reference()['geometry']))
 h,w=m['shape'];t=from_bounds(*m['bounds'],w,h)
 return tuple(rasterize([(mapping(v),1)],out_shape=(h,w),transform=t,dtype='uint8').astype(bool) for v in (g,g.buffer(buffer_m)))

def choose_component(candidate,ref):
 """Retain only connected patches intersecting historical shoreline. No gap filling."""
 if candidate.shape!=ref.shape:raise ValueError('Shape mismatch')
 labels,n=ndimage.label(candidate,structure=np.ones((3,3),bool))
 hits=np.unique(labels[ref&candidate]);hits=hits[hits>0]
 return np.isin(labels,hits) if len(hits) else np.zeros_like(candidate,bool)

def optical(a,m,k,cutoff=.15,buffer_m=500):
 if not -1<=cutoff<=1 or not 0<=k<len(m['scenes']):raise ValueError('Invalid index or cutoff')
 def band(b):
  r=m['scenes'][k]['assets'][b]['raster'][0];dn=a[f'{b}_{k}']
  offset=0. if m['scenes'][k].get('boa_offset_applied') is True else float(r.get('offset',0))
  out=dn.astype(np.float32)*float(r.get('scale',.0001))+offset
  out[dn==r.get('nodata',0)]=np.nan;return out
 g,n,s=band('green'),band('nir'),band('swir16')
 scl=a[f'scl_{k}']
 valid=np.isfinite(g)&np.isfinite(n)&np.isfinite(s)&(g>=0)&(g<=1)&(n>=0)&(n<=1)&(s>=0)&(s<=1)&(g+s>1e-6)&(g+n>1e-6)&np.isin(scl,[4,5,6])
 # Mask clouds, terrain shadows, invalid pixels, and scene-classified snow/ice.
 ndwi=np.full(g.shape,np.nan,np.float32);mndwi=ndwi.copy()
 np.divide(g-n,g+n,out=ndwi,where=valid);np.divide(g-s,g+s,out=mndwi,where=valid)
 ref,search=masks(m,buffer_m)
 candidate=valid&search&(mndwi>=cutoff)&(ndwi>=0)
 selected=choose_component(candidate,ref)
 return {'valid':valid,'reference':ref,'search':search,'water':selected,'index':mndwi,'ndwi':ndwi}

def sar(a,m,k=0,vv_db=-17,vh_db=-24,buffer_m=500):
 if not -45<=vv_db<=0 or not -45<=vh_db<=0 or not 0<=k<len(m['scenes']):raise ValueError('Invalid SAR cutoff/index')
 vv=a[f'vv_{k}'].astype(np.float64);vh=a[f'vh_{k}'].astype(np.float64)
 valid=np.isfinite(vv)&np.isfinite(vh)&(vv>0)&(vh>0)
 # Provider RTC gamma nought linear power, never assume negative dB input.
 db=np.full(vv.shape,np.nan);cross=db.copy();db[valid]=10*np.log10(vv[valid]);cross[valid]=10*np.log10(vh[valid])
 ref,search=masks(m,buffer_m);selected=choose_component(valid&search&(db<=vv_db)&(cross<=vh_db),ref)
 return {'valid':valid,'reference':ref,'search':search,'water':selected,'index':db,'vh_db':cross}

def stats(r,m):
 area=m['pixel_m']**2
 n=int((r['valid']&r['search']).sum());den=int(r['search'].sum());nr=int((r['valid']&r['reference']).sum());dr=int(r['reference'].sum())
 return {'candidate_area_m2':int(r['water'].sum())*area,'search_valid_fraction':n/den if den else None,'reference_valid_fraction':nr/dr if dr else None,'candidate_pixels':int(r['water'].sum()),'pixel_m':m['pixel_m']}

def difference(a,b,pixel):
 common=a['valid']&b['valid']&a['search']&b['search'];den=(a['search']&b['search']).sum()
 return {'common_valid_fraction':float(common.sum()/den) if den else None,'first_common_m2':int((common&a['water']).sum())*pixel**2,'last_common_m2':int((common&b['water']).sum())*pixel**2,'delta_common_m2':int((common&b['water']).sum()-(common&a['water']).sum())*pixel**2}

def polygons(r,m,date):
 h,w=m['shape'];t=from_bounds(*m['bounds'],w,h);water=r['water']
 fs=[]
 for g,val in shapes(water.astype('uint8'),mask=water,transform=t,connectivity=4):
  if val==1:fs.append({'type':'Feature','geometry':transform_geom(m['crs'],'EPSG:4326',g),'properties':{'acquisition':date,'kind':'Unreviewed surface-water candidate; not surveyed extent'}})
 return {'type':'FeatureCollection','features':fs}

"""Public ITS_LIVE image-pair NetCDF surface-motion reader with strict schema checks."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlsplit
import json,hashlib,os,tempfile
import numpy as np
import requests
from rasterio.warp import transform
from . import ARCH
from .catalog import now
def read(path,stride=1,max_error=200,exclude_interpolated=True):
 import netCDF4 as nc
 if not 1<=stride<=64 or not np.isfinite(max_error) or max_error<=0:raise ValueError('Invalid stride or error threshold')
 with nc.Dataset(path) as d:
  keys=['x','y','vx','vy','v','v_error','interp_mask','mapping','img_pair_info']
  if any(k not in d.variables for k in keys):raise ValueError('ITS_LIVE image pair schema required')
  x=np.asarray(d['x'][:]);y=np.asarray(d['y'][:])
  if x.ndim!=1 or y.ndim!=1 or len(x)*len(y)>5_000_000 or min(len(x),len(y))<2 or not np.isfinite(x).all() or not np.isfinite(y).all() or not np.all(np.diff(x)>0) or not np.all(np.diff(y)<0):raise ValueError('Unsupported/oversized coordinate grid')
  if str(d['x'].units)!='m' or str(d['y'].units)!='m':raise ValueError('Projected metres expected')
  expected=(1,len(y),len(x));sl=(0,slice(None,None,stride),slice(None,None,stride))
  def arr(k):
   v=d[k]
   if v.shape!=expected or v.dimensions!=('time','y','x'):raise ValueError('Unexpected grid dimensions')
   return np.ma.filled(np.ma.asarray(v[sl],dtype='float64'),np.nan)
  for k in ['v','vx','vy','v_error']:
   if d[k].units not in ('meter/year','m/year','m yr-1'):raise ValueError('Velocity units not metres per year')
  speed=arr('v');vx=arr('vx');vy=arr('vy');error=arr('v_error')
  # Flag value 0 means measured, but provider declares it _FillValue. Read raw
  # uint8 mask intentionally; only 0 and 1 are supported, not arbitrary fill.
  mask_var=d['interp_mask']
  if mask_var.shape!=expected or mask_var.dimensions!=('time','y','x'):raise ValueError('Bad mask dimensions')
  flagmean=getattr(mask_var,'flag_meanings','')
  if flagmean!='measured interpolated':raise ValueError('Unsupported interpolation flags')
  mask_var.set_auto_maskandscale(False);interp=np.asarray(mask_var[sl])
  valid=np.isfinite(speed)&np.isfinite(vx)&np.isfinite(vy)&np.isfinite(error)&(speed>=0)&(error>=0)&(error<=max_error)&np.isin(interp,[0,1])
  if exclude_interpolated:valid&=interp==0
  # Provider speed rounded to integers; don't recalculate with different units.
  epsg=int(d['mapping'].spatial_epsg)
  if epsg not in list(range(32601,32661))+list(range(32701,32761))+[3413,3031]:raise ValueError('Unexpected projected CRS')
  ip=d['img_pair_info'];source=str(getattr(d,'source',''))
  if 'ITS_LIVE' not in source:raise ValueError('Missing ITS_LIVE provenance')
  return {'x':x[::stride],'y':y[::stride],'speed':np.where(valid,speed,np.nan),'vx':np.where(valid,vx,np.nan),'vy':np.where(valid,vy,np.nan),'error':np.where(valid,error,np.nan),'valid':valid,'epsg':epsg,'date1':str(ip.acquisition_date_img1),'date2':str(ip.acquisition_date_img2),'pair_days':float(ip.date_dt),'source':source,'references':str(getattr(d,'references','')),'max_error':max_error,'exclude_interpolated':exclude_interpolated}
def points(d,limit=2000):
 if not 1<=limit<=5000:raise ValueError('Point limit 1..5000')
 rows,cols=np.where(d['valid'])
 if len(rows)>limit:
  i=np.linspace(0,len(rows)-1,limit,dtype=int);rows,cols=rows[i],cols[i]
 if not len(rows):return []
 lon,lat=transform(f'EPSG:{d["epsg"]}','EPSG:4326',d['x'][cols].tolist(),d['y'][rows].tolist())
 return [{'lon':a,'lat':b,'speed_m_per_year':float(d['speed'][i,j]),'error_m_per_year':float(d['error'][i,j])} for a,b,i,j in zip(lon,lat,rows,cols)]
def download(row,out,max_bytes=20_000_000):
 if not 1<=max_bytes<=50_000_000:raise ValueError('Download cap 1..50 MB')
 u=urlsplit(row['link'])
 if u.scheme!='https' or u.netloc!='its-live-data.s3.amazonaws.com' or not u.path.startswith('/velocity_image_pair/') or not u.path.endswith('.nc') or u.query or u.fragment:raise ValueError('Unexpected ITS_LIVE public asset path')
 out=Path(out);out.mkdir(parents=True,exist_ok=True);dest=out/'itslive_sample.nc'
 with tempfile.NamedTemporaryFile(dir=out,delete=False) as f:tmp=Path(f.name)
 try:
  with requests.get(row['link'],timeout=(12,60),stream=True,allow_redirects=False) as r:
   r.raise_for_status()
   if r.status_code!=200 or int(r.headers.get('Content-Length') or 0)>max_bytes:raise ValueError('Bad response or oversized asset')
   n=0
   with tmp.open('wb') as f:
    for b in r.iter_content(262144):
     n+=len(b)
     if n>max_bytes:raise ValueError('Asset exceeds cap')
     f.write(b)
  d=read(tmp,stride=8)
  metadata={'id':row['id'],'source_url':row['link'],'retrieved':now(),'bytes':n,'sha256':hashlib.sha256(tmp.read_bytes()).hexdigest(),'date1':d['date1'],'date2':d['date2'],'source':d['source'],'references':d['references']}
  os.replace(tmp,dest)
  from .catalog import write
  write(out/'itslive_sample_metadata.json',metadata)
  return metadata
 finally:tmp.unlink(missing_ok=True)
def bundled():
 p=ARCH/'itslive_sample.nc';meta=json.loads((ARCH/'itslive_sample_metadata.json').read_text())
 if hashlib.sha256(p.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Velocity sample checksum mismatch')
 return p,meta

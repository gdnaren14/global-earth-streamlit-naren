"""Bounded public STAC COG window acquisition; no full optical scenes saved."""
import argparse,io,math,json,re,hashlib,sys,concurrent.futures,os
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime,timezone
import requests,tifffile,numpy as np
from shapely.geometry import shape,box
from rasterio.warp import transform_bounds
P=argparse.ArgumentParser()
P.add_argument('--raw',type=Path,required=True);P.add_argument('--output',type=Path,required=True)
P.add_argument('--sensor',choices=['sentinel','landsat'],required=True)
A=P.parse_args();A.output.mkdir(parents=True,exist_ok=True)
ROI=(79.0,30.83,79.20,30.98);CRS='EPSG:32644'
class Remote(io.RawIOBase):
 def __init__(self,u):
  self.u=u;self.pos=0;self.transferred=0;self.b,self.size=self.fetch(0,65535)
 def fetch(self,a,b):
  if b-a+1>20_000_000:raise ValueError('Range too large')
  with requests.get(self.u,headers={'Range':f'bytes={a}-{b}','Accept-Encoding':'identity','User-Agent':'GlacierTwin/1.0B'},timeout=(25,55),stream=True) as r:
   if r.status_code!=206:raise ValueError(f'Range status {r.status_code}')
   m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
   if not m:raise ValueError('No valid Content-Range')
   x,y,n=map(int,m.groups())
   if x!=a or y!=min(b,n-1):raise ValueError('Unexpected range')
   z=r.content
   if len(z)!=y-x+1:raise ValueError('Wrong byte length')
   self.transferred+=len(z)
   if self.transferred>60_000_000:raise ValueError('Asset transfer cap exceeded')
   return z,n
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,n,whence=0):
  self.pos=n+(0 if whence==0 else self.pos if whence==1 else self.size);return self.pos
 def read(self,n=-1):
  n=min(self.size-self.pos,n if n>=0 else self.size)
  if n<=0:return b''
  a=self.pos;self.pos+=n
  if 0<=a<a+n<=len(self.b):return self.b[a:a+n]
  return self.fetch(a,a+n-1)[0]
def select(file):
 d=json.loads(file.read_text())
 options=[x for x in d['features'] if shape(x['geometry']).covers(box(*ROI)) and x['properties'].get('proj:epsg')==32644 and (A.sensor=='sentinel' or x['properties'].get('platform') in ['landsat-8','landsat-9'])]
 if not options:raise ValueError('No full-window candidate')
 return min(options,key=lambda x:x['properties'].get('eo:cloud_cover',100))
files=['s2_2020.json','s2_2025.json'] if A.sensor=='sentinel' else ['pc_2016.json','pc_2025.json']
scenes=[select(A.raw/f) for f in files];pix=20 if A.sensor=='sentinel' else 30
w,s,e,n=transform_bounds('EPSG:4326',CRS,*ROI);w=math.floor(w/pix)*pix;s=math.floor(s/pix)*pix;e=math.ceil(e/pix)*pix;n=math.ceil(n/pix)*pix
xx=w+pix/2+np.arange(round((e-w)/pix))*pix;yy=n-pix/2-np.arange(round((n-s)/pix))*pix
bands=('green','swir16','nir','scl') if A.sensor=='sentinel' else ('green','swir16','nir08','qa_pixel','qa_radsat')
def fetch_band(k,b):
 asset=scenes[k]['assets'][b];url=asset['href'];host=urlsplit(url).hostname
 if host=='landsateuwest.blob.core.windows.net':
  # Ephemeral public SAS signed by official PC endpoint. Persist base URL only.
  response=requests.get('https://planetarycomputer.microsoft.com/api/sas/v1/sign',params={'href':url},timeout=(25,50));response.raise_for_status();u=response.json()['href']
  if urlsplit(u).hostname!=host:raise ValueError('Unexpected SAS host')
 elif host=='sentinel-cogs.s3.us-west-2.amazonaws.com':u=url
 else:raise ValueError('Unsupported source host')
 f=Remote(u)
 with tifffile.TiffFile(f) as tf:
  pg=tf.pages[0];dx,dy=pg.tags['ModelPixelScaleTag'].value[:2];ox,oy=pg.tags['ModelTiepointTag'].value[3:5]
  cf=np.floor((xx-ox)/dx).astype(int);rf=np.floor((oy-yy)/dy).astype(int)
  if cf.min()<0 or rf.min()<0 or cf.max()>=pg.imagewidth or rf.max()>=pg.imagelength:raise ValueError('Crop out of bounds')
  tw,th=pg.tilewidth,pg.tilelength
  if not tw or not th or pg.samplesperpixel!=1:raise ValueError('Expected single-band tiled GeoTIFF')
  nx=math.ceil(pg.imagewidth/tw);out=np.empty((len(yy),len(xx)),pg.dtype)
  for tr in np.unique(rf//th):
   for tc in np.unique(cf//tw):
    idx=int(tr*nx+tc);off=pg.dataoffsets[idx];cnt=pg.databytecounts[idx]
    rr=np.where(rf//th==tr)[0];cc=np.where(cf//tw==tc)[0]
    if cnt<=0:raise ValueError('Sparse TIFF tile not handled')
    z,_=f.fetch(off,off+cnt-1);v=pg.decode(z,idx)[0].squeeze()
    out[np.ix_(rr,cc)]=v[np.ix_(rf[rr]%th,cf[cc]%tw)]
 print('DONE',A.sensor,k,b,out.shape,out.min(),out.max(),f.transferred,flush=True)
 return f'{b}_{k}',out
def one(k,b):
 import time
 cache=A.raw/f'{A.sensor}_{scenes[k]["id"]}_{b}.npy'
 if cache.is_file():return f'{b}_{k}',np.load(cache,allow_pickle=False)
 for attempt in range(3):
  try:
   key,out=fetch_band(k,b);np.save(cache,out);return key,out
  except Exception as exc:
   print('RETRY',k,b,type(exc).__name__,flush=True)
   if attempt==2:raise RuntimeError(f'Band unavailable: {k} {b}') from None
   time.sleep(2**attempt)
print('Selected',[(x['id'],x['properties']['datetime'],x['properties'].get('eo:cloud_cover')) for x in scenes],flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
 arrays=dict(f.result() for f in [ex.submit(one,k,b) for k in range(2) for b in bands])
arrays.update(x=xx,y=yy)
p=A.output/(A.sensor+'_pair.npz');np.savez_compressed(p,**arrays)
m={'sensor':A.sensor,'crs':CRS,'pixel_m':pix,'bounds':[w,s,e,n],'requested_bbox_wgs84':ROI,'shape':[len(yy),len(xx)],'retrieved_utc':datetime.now(timezone.utc).isoformat(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'catalogue':'https://earth-search.aws.element84.com/v1/search' if A.sensor=='sentinel' else 'https://planetarycomputer.microsoft.com/api/stac/v1/search','scenes':[{'id':x['id'],'datetime':x['properties']['datetime'],'cloud_cover':x['properties']['eo:cloud_cover'],'boa_offset_applied':x['properties'].get('earthsearch:boa_offset_applied'),'processing_baseline':x['properties'].get('s2:processing_baseline'),'assets':{b:{'href':x['assets'][b]['href'],'raster':x['assets'][b].get('raster:bands',[])} for b in bands}} for x in scenes]}
(A.output/(A.sensor+'_pair.json')).write_text(json.dumps(m,indent=2))

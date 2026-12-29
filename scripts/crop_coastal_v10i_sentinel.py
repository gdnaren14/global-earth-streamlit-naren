import sys
from pathlib import Path
import io,json,urllib.request,re,concurrent.futures,os,hashlib,math
from datetime import datetime,timezone
import tifffile,numpy as np
import rasterio
from rasterio.warp import transform_bounds,transform
class Remote(io.RawIOBase):
 def __init__(self,u):
  self.u=u;self.pos=0;self.cache={};b,sz=self.fetch(0,65535);self.size=sz;self.cache[0]=b
 def fetch(self,a,b):
  with urllib.request.urlopen(urllib.request.Request(self.u,headers={'Range':f'bytes={a}-{b}','User-Agent':'CoastalTwin/1.0I'}),timeout=30) as r:
   if r.status!=206:raise ValueError('Server did not honor range')
   s,e,n=map(int,re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers['Content-Range']).groups());v=r.read()
   if s!=a or e!=min(b,n-1) or len(v)!=e-s+1:raise ValueError('Bad range response')
  return v,n
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,n,whence=0):
  self.pos=n+(0 if whence==0 else self.pos if whence==1 else self.size);return self.pos
 def read(self,n=-1):
  n=min(self.size-self.pos,n if n>=0 else self.size)
  if n<=0:return b''
  a=self.pos;self.pos+=n
  # TIFF metadata and exact tile byte ranges, no whole asset download.
  if a<65536 and a+n<=len(self.cache[0]):return self.cache[0][a:a+n]
  return self.fetch(a,a+n-1)[0]
raw=Path(sys.argv[1] if len(sys.argv)>1 else "raw_i")
scenes=[]
for p in ('stac2','stac'):
 d=json.load(open(raw/(p+'.json')))
 scenes.append(next(x for x in sorted(d['features'],key=lambda v:v['properties'].get('eo:cloud_cover',100)) if '_43PDQ_' in x['id']))
w,s,e,n=transform_bounds('EPSG:4326','EPSG:32643',74.77,12.84,74.87,12.99);w=math.floor(w/20)*20;s=math.floor(s/20)*20;e=math.ceil(e/20)*20;n=math.ceil(n/20)*20
shape=(int((n-s)/20),int((e-w)/20));xx=w+10+np.arange(shape[1])*20;yy=n-10-np.arange(shape[0])*20
def one(k,asset):
 z=scenes[k]['assets'][asset];u=z['href'];f=Remote(u)
 with tifffile.TiffFile(f) as tf:
  pg=tf.pages[0]; dx,dy=pg.tags['ModelPixelScaleTag'].value[:2];ox,oy=pg.tags['ModelTiepointTag'].value[3:5];cf=np.floor((xx-ox)/dx).astype(int);rf=np.floor((oy-yy)/dy).astype(int)
  assert cf.min()>=0 and rf.min()>=0 and cf.max()<pg.imagewidth and rf.max()<pg.imagelength
  tw,th=pg.tilewidth,pg.tilelength;nx=math.ceil(pg.imagewidth/tw)
  print(k,asset,pg.compression,pg.shape,(tw,th),len(pg.dataoffsets),flush=True)
  out=np.empty(shape,pg.dtype)
  tasks=[]
  for tr in np.unique(rf//th):
   for tc in np.unique(cf//tw):
    idx=int(tr*nx+tc);off=pg.dataoffsets[idx];cnt=pg.databytecounts[idx];tasks.append((tr,tc,idx,off,cnt))
  def tile(t):
   tr,tc,i,off,cnt=t;b,_=f.fetch(off,off+cnt-1);dec=pg.decode(b,i)[0].squeeze();rr=np.where(rf//th==tr)[0];cc=np.where(cf//tw==tc)[0]
   return rr,cc,dec[np.ix_(rf[rr]%th,cf[cc]%tw)]
  with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
   for rr,cc,a in ex.map(tile,tasks):out[np.ix_(rr,cc)]=a
  print('DONE',k,asset,out.shape,out.min(),out.max(),flush=True)
  return f'{asset}_{k}',out
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:a=dict(f.result() for f in [ex.submit(one,k,asset) for k in range(2) for asset in ('green','nir','scl')])
x,y=np.meshgrid(xx,yy);lon,lat=transform('EPSG:32643','EPSG:4326',x.ravel(),y.ravel());a.update(x=xx,y=yy,lat=np.array(lat).reshape(shape),lon=np.array(lon).reshape(shape))
np.savez_compressed(raw/'mangaluru_pair.npz',**a)
m=dict(crs='EPSG:32643',pixel_m=20,bounds=[w,s,e,n],shape=list(shape),retrieved_utc=datetime.now(timezone.utc).isoformat(),scenes=[dict(id=z['id'],datetime=z['properties']['datetime'],cloud_cover=z['properties']['eo:cloud_cover'],assets={k:z['assets'][k]['href'] for k in ('green','nir','scl')},reflectance_scale=.0001,reflectance_offset=-.1) for z in scenes],sha256=hashlib.sha256(open(raw/'mangaluru_pair.npz','rb').read()).hexdigest())
json.dump(m,open(raw/'mangaluru_pair.json','w'),indent=2)

import sys,io,json,hashlib,urllib.request,re,zipfile,concurrent.futures
from pathlib import Path
import numpy as np
import rasterio
from rasterio.io import MemoryFile
from rasterio.windows import from_bounds
from datetime import datetime,timezone
class Remote(io.RawIOBase):
 def __init__(self,u):
  self.u=u;self.pos=0;self.b,self.size=self.fetch(0,65535)
 def fetch(self,a,b):
  with urllib.request.urlopen(urllib.request.Request(self.u,headers={'Range':f'bytes={a}-{b}','User-Agent':'CoastalTwin/1.0J'}),timeout=40) as r:
   if r.status!=206:raise ValueError(f'Server did not honor range: {r.status}')
   s,e,n=map(int,re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers['Content-Range']).groups());v=r.read()
   if s!=a or e!=min(b,n-1) or len(v)!=e-s+1:raise ValueError('Bad range response')
  return v,n
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,n,whence=0):self.pos=n+(0 if whence==0 else self.pos if whence==1 else self.size);return self.pos
 def read(self,n=-1):
  n=min(self.size-self.pos,n if n>=0 else self.size)
  if n<=0:return b''
  a=self.pos;self.pos+=n
  if a+n<=len(self.b):return self.b[a:a+n]
  return self.fetch(a,a+n-1)[0]
raw=Path(sys.argv[1] if len(sys.argv)>1 else 'raw_j')
def one(year):
 u=f'https://zenodo.org/records/6894273/files/gmw_v3_{year}_gtiff.zip?download=1'
 # Local tile within 1 degree N13E074. Need exact same pixel grid for 1996 and 2020.
 with zipfile.ZipFile(Remote(u)) as z:
  names=[x for x in z.namelist() if 'N13E074' in x.upper() and x.lower().endswith('.tif')]
  print(year,len(z.namelist()),names,flush=True)
  assert len(names)==1
  b=z.read(names[0])
 with MemoryFile(b) as f:
  with f.open() as d:
   print(year,d.crs,d.transform,d.shape,d.nodata,d.bounds,flush=True)
   assert d.crs.to_epsg()==4326
   win=from_bounds(74.75,12.80,74.94,12.99,d.transform).round_offsets().round_lengths()
   a=d.read(1,window=win);t=d.window_transform(win)
   meta=dict(year=year,url=u,member=names[0],source_tile_sha256=hashlib.sha256(b).hexdigest(),crs='EPSG:4326',transform=list(t)[:6],shape=list(a.shape),nodata=d.nodata,values=np.unique(a).tolist(),retrieved_utc=datetime.now(timezone.utc).isoformat())
   print(year,a.shape,np.unique(a,return_counts=True),flush=True)
 return a,meta
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:a,b=list(ex.map(one,[1996,2020]))
assert a[1]['transform']==b[1]['transform'] and a[0].shape==b[0].shape
np.savez_compressed(raw/'gmw_pair.npz',classes_1996=a[0],classes_2020=b[0])
json.dump(dict(sources=[a[1],b[1]],sha256=hashlib.sha256((raw/'gmw_pair.npz').read_bytes()).hexdigest()),open(raw/'gmw_pair.json','w'),indent=2)

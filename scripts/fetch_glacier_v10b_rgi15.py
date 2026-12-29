import io,requests,zipfile,re
from pathlib import Path
url='https://cluster.klima.uni-bremen.de/~oggm/rgi/rgi62.zip'
class Remote(io.RawIOBase):
 def __init__(self):self.pos=0;self.size=None;self.fetch(0,0)
 def fetch(self,a,b):
  r=requests.get(url,headers={'Range':f'bytes={a}-{b}','Accept-Encoding':'identity'},timeout=(20,90));r.raise_for_status()
  m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''));assert m and int(m[1])==a and int(m[2])==b and len(r.content)==b-a+1
  self.size=int(m[3]);return r.content
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,o,w=0):self.pos=o+(0 if w==0 else self.pos if w==1 else self.size);return self.pos
 def read(self,n=-1):
  n=min(n if n>=0 else self.size,self.size-self.pos)
  if n<=0:return b''
  a=self.pos;self.pos+=n
  return b''.join(self.fetch(i,min(a+n-1,i+3999999)) for i in range(a,a+n,4000000))
with zipfile.ZipFile(Remote()) as z:
 name=next(x for x in z.namelist() if x.endswith('15_rgi62_SouthAsiaEast.zip'));print(name,z.getinfo(name).file_size,flush=True)
 Path('glacier_b_raw/rgi15.zip').write_bytes(z.read(name))

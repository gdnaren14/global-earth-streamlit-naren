"""Acquire fixed study-window COGs by verified HTTP byte ranges. No full SAR scenes."""
import argparse,io,math,json,re,hashlib,concurrent.futures,time
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime,timezone
import requests,tifffile,numpy as np
from shapely.geometry import shape,box
from rasterio.warp import transform_bounds
from rasterio.transform import from_bounds
import rasterio
P=argparse.ArgumentParser();P.add_argument('--raw',type=Path,required=True);P.add_argument('--output',type=Path,required=True);P.add_argument('--kind',choices=['optical','sar','dem'],required=True);A=P.parse_args()
A.output.mkdir(exist_ok=True,parents=True)
ROI=(86.90,27.875,86.965,27.925);CRS='EPSG:32645';PIX=20
class Remote(io.RawIOBase):
 def __init__(self,u):self.u=u;self.pos=0;self.total=0;self.b,self.size=self.fetch(0,65535)
 def fetch(self,a,b):
  if b-a+1>20_000_000:raise ValueError('Range too large')
  with requests.get(self.u,headers={'Range':f'bytes={a}-{b}','Accept-Encoding':'identity'},timeout=(15,50),stream=True) as r:
   if r.status_code!=206:raise ValueError('Range status '+str(r.status_code))
   m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
   if not m:raise ValueError('Missing range metadata')
   x,y,n=map(int,m.groups())
   if x!=a or y!=min(b,n-1):raise ValueError('Unexpected range')
   z=r.content;self.total+=len(z)
   if len(z)!=y-x+1 or self.total>50_000_000:raise ValueError('Invalid length or transfer limit')
   return z,n
 def seekable(self):return True
 def readable(self):return True
 def tell(self):return self.pos
 def seek(self,n,whence=0):self.pos=n+(0 if whence==0 else self.pos if whence==1 else self.size);return self.pos
 def read(self,n=-1):
  n=min(self.size-self.pos,n if n>=0 else self.size)
  if n<=0:return b''
  a=self.pos;self.pos+=n
  return self.b[a:a+n] if 0<=a<a+n<=len(self.b) else self.fetch(a,a+n-1)[0]
def grid(roi,pix):
 w,s,e,n=transform_bounds('EPSG:4326',CRS,*roi);w=math.floor(w/pix)*pix;s=math.floor(s/pix)*pix;e=math.ceil(e/pix)*pix;n=math.ceil(n/pix)*pix
 return [w,s,e,n],w+pix/2+np.arange(round((e-w)/pix))*pix,n-pix/2-np.arange(round((n-s)/pix))*pix
def select(file):
 x=json.loads(file.read_text())['features'];x=[i for i in x if shape(i['geometry']).covers(box(*ROI)) and i['properties'].get('proj:epsg')==32645]
 if not x:raise ValueError('No full extent')
 selection=A.raw/'scl_selection.json'
 if file.name.startswith('s2_') and selection.exists():
  key=json.loads(selection.read_text())['selected'][file.stem.split('_')[1]]
  return next(v for v in x if v['id']==key)
 return min(x,key=lambda a:a['properties'].get('eo:cloud_cover',100))
def band(item,b,xx,yy):
 a=item['assets'][b];url=a['href'];host=urlsplit(url).hostname
 if host=='sentinel1euwestrtc.blob.core.windows.net':
  r=requests.get('https://planetarycomputer.microsoft.com/api/sas/v1/sign',params={'href':url},timeout=30);r.raise_for_status();url2=r.json()['href']
  if urlsplit(url2).hostname!=host:raise ValueError('Unexpected signed host')
 elif host=='sentinel-cogs.s3.us-west-2.amazonaws.com':url2=url
 else:raise ValueError('Unsupported provider')
 f=Remote(url2)
 with tifffile.TiffFile(f) as tf:
  pg=tf.pages[0];dx,dy=pg.tags['ModelPixelScaleTag'].value[:2];ox,oy=pg.tags['ModelTiepointTag'].value[3:5]
  cf=np.floor((xx-ox)/dx).astype(int);rf=np.floor((oy-yy)/dy).astype(int)
  if min(cf.min(),rf.min())<0 or cf.max()>=pg.imagewidth or rf.max()>=pg.imagelength:raise ValueError('Outside asset')
  tw,th=pg.tilewidth,pg.tilelength
  if not tw or not th or pg.samplesperpixel!=1:raise ValueError('Single band tiled GeoTIFF required')
  nx=math.ceil(pg.imagewidth/tw);out=np.empty((len(yy),len(xx)),pg.dtype)
  for tr in np.unique(rf//th):
   for tc in np.unique(cf//tw):
    idx=int(tr*nx+tc);off=pg.dataoffsets[idx];cnt=pg.databytecounts[idx];rr=np.where(rf//th==tr)[0];cc=np.where(cf//tw==tc)[0]
    if cnt<=0:raise ValueError('Sparse tile unsupported')
    arr=pg.decode(f.fetch(off,off+cnt-1)[0],idx)[0].squeeze()
    out[np.ix_(rr,cc)]=arr[np.ix_(rf[rr]%th,cf[cc]%tw)]
 print('DONE',item['id'],b,out.shape,np.nanmin(out),np.nanmax(out),f.total,flush=True)
 return out
def persist(name,arrays,metadata):
 p=A.output/(name+'.npz');np.savez_compressed(p,**arrays);metadata['sha256']=hashlib.sha256(p.read_bytes()).hexdigest();metadata['retrieved_utc']=datetime.now(timezone.utc).isoformat();(A.output/(name+'.json')).write_text(json.dumps(metadata,indent=2))
def run():
 if A.kind=='dem':
  # 90 m analysis grid on bounded regional window; the source is a Copernicus DSM, not a hydrologically corrected DEM.
  b,x,y=grid((86.83,27.80,86.99,27.95),90);item=json.loads((A.raw/'dem_stac.json').read_text())['features'][0];href=item['assets']['data']['href'];url=href.replace('s3://copernicus-dem-30m/','https://copernicus-dem-30m.s3.amazonaws.com/')
  raw=A.raw/'imja_dem.tif'
  if not raw.exists():
   with requests.get(url,stream=True,timeout=(15,90)) as r:
    r.raise_for_status();chunks=[];size=0
    for c in r.iter_content(1024*1024):
     size+=len(c)
     if size>70_000_000:raise ValueError('DEM too large')
     chunks.append(c)
    raw.write_bytes(b''.join(chunks))
  from rasterio.warp import reproject,Resampling
  z=np.full((len(y),len(x)),np.nan,np.float32)
  with rasterio.open(raw) as ds:reproject(rasterio.band(ds,1),z,src_transform=ds.transform,src_crs=ds.crs,src_nodata=ds.nodata,dst_transform=from_bounds(*b,len(x),len(y)),dst_crs=CRS,dst_nodata=np.nan,resampling=Resampling.bilinear)
  persist('imja_dem',{'elevation':z,'x':x,'y':y},{'source':href,'id':item['id'],'vertical_reference':'EGM2008 orthometric DSM reference; not lake stage','crs':CRS,'pixel_m':90,'bounds':b,'shape':list(z.shape),'source_sha256':hashlib.sha256(raw.read_bytes()).hexdigest()})
  print('DONE DEM',z.shape,np.nanmin(z),np.nanmax(z),flush=True);return
 bounds,x,y=grid(ROI,PIX)
 scenes=[select(A.raw/f's2_{year}.json') for year in (2017,2025,2026)] if A.kind=='optical' else [next(f for f in json.loads((A.raw/'sar.json').read_text())['features'] if '20251020T121356' in f['id']), select(A.raw/'sar.json')]
 bands=('green','nir','swir16','scl') if A.kind=='optical' else ('vv','vh')
 print('SELECTED',[(s['id'],s['properties'].get('eo:cloud_cover')) for s in scenes],flush=True)
 def one(k,b):
  s=scenes[k];cache=A.raw/f"{s['id']}_{b}.npy"
  if cache.exists():return f'{b}_{k}',np.load(cache,allow_pickle=False)
  for attempt in range(3):
   try:
    a=band(s,b,x,y);np.save(cache,a);return f'{b}_{k}',a
   except Exception as e:
    print('RETRY',k,b,type(e).__name__,flush=True)
    if attempt==2:raise RuntimeError(f'Band unavailable {k} {b}') from None
    time.sleep(2**attempt)
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:arrays=dict(f.result() for f in [ex.submit(one,k,b) for k in range(len(scenes)) for b in bands])
 arrays.update(x=x,y=y)
 persist('imja_'+A.kind,arrays,{'sensor':A.kind,'crs':CRS,'pixel_m':PIX,'bounds':bounds,'shape':[len(y),len(x)],'requested_bbox_wgs84':ROI,'scenes':[{'id':s['id'],'datetime':s['properties']['datetime'],'cloud_cover':s['properties'].get('eo:cloud_cover'),'boa_offset_applied':s['properties'].get('earthsearch:boa_offset_applied'),'processing_baseline':s['properties'].get('s2:processing_baseline'),'relative_orbit':s['properties'].get('sat:relative_orbit'),'orbit_state':s['properties'].get('sat:orbit_state'),'assets':{b:{'href':s['assets'][b]['href'],'raster':s['assets'][b].get('raster:bands',[]),'description':s['assets'][b].get('description')} for b in bands}} for s in scenes]})
if __name__=='__main__':run()

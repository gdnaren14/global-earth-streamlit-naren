"""Local terrain-derived catchment proxy using priority flood and descending D8 neighbors.
No channel hydraulics, no river inundation simulation. Boundaries may clip real upstream flow.
"""
import heapq
import numpy as np
from rasterio.transform import from_bounds,rowcol,xy
from rasterio.warp import transform
from . import imagery
NBR=[(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
def drainage(elevation,pixel):
 z=np.asarray(elevation,float)
 if z.ndim!=2 or min(z.shape)<3 or z.size>250000 or not np.isfinite(z).all() or not np.isfinite(pixel) or pixel<=0:raise ValueError('Finite bounded DSM required')
 h,w=z.shape;n=h*w;f=z.copy();seen=np.zeros(z.shape,bool);parent=np.full(n,-1,np.int64);rank=np.full(n,-1,np.int64);order=[];heap=[]
 for r in range(h):
  for c in range(w):
   if r in (0,h-1) or c in (0,w-1):
    seen[r,c]=True;heapq.heappush(heap,(f[r,c],r,c))
 while heap:
  a,r,c=heapq.heappop(heap);i=r*w+c;rank[i]=len(order);order.append(i)
  for dr,dc in NBR:
   rr,cc=r+dr,c+dc
   if 0<=rr<h and 0<=cc<w and not seen[rr,cc]:
    seen[rr,cc]=True;f[rr,cc]=max(z[rr,cc],a);parent[rr*w+cc]=i;heapq.heappush(heap,(f[rr,cc],rr,cc))
 # Choose steepest filled-surface descent where one exists to a prior-ranked cell; use flood parent on flats.
 receiver=parent.copy()
 for i in order:
  r,c=divmod(i,w)
  if r in (0,h-1) or c in (0,w-1):continue
  best=0.
  for dr,dc in NBR:
   rr,cc=r+dr,c+dc;j=rr*w+cc
   if rank[j]>=rank[i]:continue
   slope=(f[r,c]-f[rr,cc])/(pixel*np.hypot(dr,dc))
   if slope>best:best=slope;receiver[i]=j
 accumulation=np.ones(n,np.int64)
 for i in reversed(order):
  j=receiver[i]
  if j>=0:accumulation[j]+=accumulation[i]
 return {'filled':f,'receiver':receiver,'rank':rank,'order':np.array(order),'accumulation':accumulation.reshape(h,w),'shape':z.shape}

def catchment(d,r,c):
 h,w=d['shape']
 if not 0<=r<h or not 0<=c<w:raise ValueError('Outside grid')
 source=r*w+c;mask=np.zeros(h*w,bool);mask[source]=True
 for i in d['order']:
  j=d['receiver'][i]
  if j>=0 and mask[j]:mask[i]=True
 result=mask.reshape(h,w);edge=bool(result[:2,:].any() or result[-2:,:].any() or result[:,:2].any() or result[:,-2:].any())
 return result,edge

def downstream(d,r,c):
 h,w=d['shape']
 if not 0<=r<h or not 0<=c<w:raise ValueError('Outside grid')
 i=r*w+c;out=[]
 while i>=0:
  out.append(divmod(i,w));i=d['receiver'][i]
  if len(out)>h*w:raise RuntimeError('Routing cycle')
 return out

def nearest_outlet(d,m,lon,lat,window=4):
 h,w=d['shape'];t=from_bounds(*m['bounds'],w,h);x,y=transform('EPSG:4326',m['crs'],[lon],[lat]);r,c=rowcol(t,x[0],y[0])
 if not 0<=r<h or not 0<=c<w:raise ValueError('Outlet outside DEM')
 r0=max(1,r-window);r1=min(h-1,r+window+1);c0=max(1,c-window);c1=min(w-1,c+window+1)
 if r0>=r1 or c0>=c1:raise ValueError('Outlet near DEM edge')
 q=d['accumulation'][r0:r1,c0:c1];rr,cc=np.unravel_index(q.argmax(),q.shape);return r0+rr,c0+cc

def coords(m,cells):
 h,w=m['shape'];t=from_bounds(*m['bounds'],w,h);r,c=zip(*cells);x,y=xy(t,r,c,offset='center');lon,lat=transform(m['crs'],'EPSG:4326',list(x),list(y));return list(zip(lon,lat))

def default():
 a,m=imagery.load('dem');d=drainage(a['elevation'],m['pixel_m'])
 # Generic maximum-accumulation interior cell (20-cell margin), not certified lake outlet or gauge.
 margin=20;w=d['accumulation'][margin:-margin,margin:-margin];r,c=np.unravel_index(w.argmax(),w.shape);r+=margin;c+=margin
 mask,edge=catchment(d,r,c);return a,m,d,(r,c),mask,edge

"""Local DSM priority-flood D8; adapted from GLO V1.0D. No inundation or river validation."""
import heapq, numpy as np, pandas as pd, io
from .science import dem,rowcol,coords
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


def local_route(lon,lat,window=0):
 z,m=dem();d=drainage(z,m['pixel_m']);r,c=rowcol(m,lon,lat)
 if not 0<=window<=5:raise ValueError('snap window')
 if window:
  y0,y1=max(0,r-window),min(z.shape[0],r+window+1);x0,x1=max(0,c-window),min(z.shape[1],c+window+1)
  a,b=np.unravel_index(d['accumulation'][y0:y1,x0:x1].argmax(),(y1-y0,x1-x0));r,c=y0+a,x0+b
 cells=downstream(d,r,c);mask,touches=catchment(d,r,c);ll=coords(m,cells)
 length=sum(np.hypot(a[0]-b[0],a[1]-b[1])*m['pixel_m'] for a,b in zip(cells[:-1],cells[1:]))
 return {'z':z,'m':m,'cells':cells,'lonlat':ll,'length_m':float(length),'catchment_km2':float(mask.sum()*m['pixel_m']**2/1e6),'catchment_clipped':touches,'mask':mask,'end_boundary':bool(cells[-1][0] in (0,z.shape[0]-1) or cells[-1][1] in (0,z.shape[1]-1))}
def reach_csv(buf,start):
 if len(buf)>5_000_000:raise ValueError('file exceeds cap')
 d=pd.read_csv(io.BytesIO(buf),dtype={'HYRIV_ID':str,'NEXT_DOWN':str})
 if not {'HYRIV_ID','NEXT_DOWN','LENGTH_KM'}<=set(d) or not 1<=len(d)<=100000 or d.HYRIV_ID.isna().any() or d.NEXT_DOWN.isna().any() or d.HYRIV_ID.duplicated().any():raise ValueError('reach schema')
 d['LENGTH_KM']=pd.to_numeric(d.LENGTH_KM,errors='coerce')
 if not np.isfinite(d.LENGTH_KM).all() or not d.LENGTH_KM.between(0,10000).all() or not d.HYRIV_ID.str.fullmatch(r'[1-9]\d*').all() or not d.NEXT_DOWN.str.fullmatch(r'0|[1-9]\d*').all():raise ValueError('reach fields')
 dic=d.set_index('HYRIV_ID').to_dict('index')
 if start not in dic:raise ValueError('unknown reach')
 seen=set();ids=[];x=start
 while x!='0' and x in dic:
  if x in seen:raise ValueError('cycle in selected chain')
  seen.add(x);ids.append(x);x=dic[x]['NEXT_DOWN']
 result=d.set_index('HYRIV_ID').loc[ids].reset_index()
 return result, 'terminal outlet recorded' if x=='0' else 'downstream reach missing from supplied subset'

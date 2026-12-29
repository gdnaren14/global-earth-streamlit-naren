"""Deterministic fictional observations, not regional deformation measurements."""
from datetime import date,timedelta
import numpy as np
from .ingest import Cube
from .timeseries import years
REGIONS={
'global':('Demonstration grid',75.5,13.0,.025),
'himalaya':('Himalayan research window',85.0,28.2,.06),
'western_ghats':('Western Ghats / Karnataka research window',75.55,12.93,.025),
'mining':('Hypothetical mining research window',76.5,15.1,.015),
'reservoir':('Hypothetical reservoir research window',76.0,12.5,.015),
'peru':('Peru research window',-76.2,-12.0,.04)}
def make(region='global'):
    label,lon,lat,step=REGIONS[region];d=[str(date(2024,1,1)+timedelta(days=48*i)) for i in range(22)]
    h,w=32,44;rr,cc=np.indices((h,w));x=lon+(np.arange(w)-(w-1)/2)*step;y=lat-(np.arange(h)-(h-1)/2)*step
    m=np.exp(-((rr-17)**2/90+(cc-23)**2/130));t=years(d);vel=.032*m-.009*(cc/w);vel-=vel[0,0]
    a=t[:,None,None]*vel
    noise=np.random.default_rng(849).normal(0,.001,(len(d),h,w));noise-=noise[:,0,0,None,None];noise-=noise[0:1]
    a=a+noise
    return Cube(d,a,x,y,'SYNTHETIC '+label+' — not actual observations','Fictional deformation field, arbitrary pattern, spatial reference pixel (0,0), positive LOS away.')
def network(region='global'):
    c=make(region);pairs=[];delta=[];q=[];rng=np.random.default_rng(71)
    for i in range(len(c.dates)-1):
        for j in range(i+1,min(i+4,len(c.dates))):
            pairs.append((c.dates[i],c.dates[j]));delta.append(c.values[j]-c.values[i])
            coh=rng.uniform(.65,.98,c.values.shape[1:]);coh[0,0]=.96;coh[3:5,5:9]=.15;q.append(coh)
    return c,pairs,np.asarray(delta),np.asarray(q)
def scatterers():
    rng=np.random.default_rng(222);a=rng.uniform(.8,1.5,(1,32,44))*(1+rng.normal(0,.08,(22,32,44)));p=rng.normal(0,.18,a.shape)
    a[:,3:14,4:18]*=rng.uniform(.1,2.5,a[:,3:14,4:18].shape);p[:,17:25,22:35]=rng.uniform(-np.pi,np.pi,p[:,17:25,22:35].shape)
    return a,p

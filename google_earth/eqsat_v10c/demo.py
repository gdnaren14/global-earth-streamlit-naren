"""Synthetic data expressly not real satellite or ground observations."""
import numpy as np
from .interferometry import translate
from .geodesy import look_vector
from .pipeline import process

def prepared():
    rng=np.random.default_rng(197);r,c=np.indices((72,84));a=(.3+rng.random(r.shape))*np.exp(1j*rng.uniform(-np.pi,np.pi,r.shape))
    truth=.105*r+.085*c
    topo=.025*r+.08*np.sin(c/12)
    tropo=.2*np.sin(r/14)+.3*np.cos(c/15)
    iono=.14*np.sin((r+c)/22)
    b=a*np.exp(-1j*(truth+topo+tropo+iono))
    x=520000+60*np.arange(a.shape[1]);y=1450000-60*np.arange(a.shape[0])
    return {'reference':a,'secondary':translate(b,(2,-3)),'x':x,'y':y,'truth':truth,'topo':topo,'tropo':tropo,'iono':iono}

def result():
    a=prepared()
    return process(a['reference'],a['secondary'],a['x'],a['y'],32643,.0555,1,(10,10),[(k,a[v],False,1) for k,v in [('topographic','topo'),('tropospheric','tropo'),('ionospheric','iono')]],'SYNTHETIC prepared compatible radar arrays — NOT Karnataka observations')

def geometry():
    rows=[(35,78),(38,282),(59,160),(47,12)]
    a=np.array([look_vector(*r) for r in rows]);x=np.array([.025,-.014,.042])
    return rows,a@x,np.full(4,.004),x

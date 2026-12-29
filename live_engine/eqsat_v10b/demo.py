"""Deliberately synthetic arrays for regression and user training; never live observations."""
import numpy as np
from datetime import date,timedelta
from .insar import Grid
from .gnss import FIELDS
def grid():
    n,m=80,100;yy,xx=np.mgrid[:n,:m]
    phase=(5*np.exp(-((xx-62)**2+(yy-40)**2)/400)-3*np.exp(-((xx-38)**2+(yy-40)**2)/350)).astype(float)
    co=np.clip(.91-.62*np.exp(-((xx-60)**2+(yy-36)**2)/90),0,1)
    k=np.ones((n,m),dtype='int32');k[:,85:]=2;k[:3]=0;phase[:3]=np.nan;co[:3]=np.nan
    return Grid(phase,co,k,600000+np.arange(m)*80,1470000-np.arange(n)*80,32643,.24,'SYNTHETIC training fixture — not a satellite observation')
def positions():
    out=[]
    for i in range(29):
        d=date(2025,1,1)+timedelta(days=i);after=i>=15
        out.append(dict(zip(FIELDS,('SYN1',d.isoformat(),1+(.012 if after else 0)+.0005*np.sin(i),2+(-.006 if after else 0)+.0004*np.cos(i),3+(.003 if after else 0)+.0008*np.sin(i/2),.002,.002,.005))))
    return out

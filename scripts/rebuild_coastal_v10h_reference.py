"""Explicit optional re-download of PSMSL and fixed Hurricane Sandy reference."""
from datetime import date
from live_engine.coastal_v10h import providers as p
def main():
    st='8518750';start=date(2012,10,26);end=date(2012,11,2)
    u=p.noaa_url(st,'hourly_height',start,end);v=p.noaa_url(st,'predictions',start,end,'h')
    raw,pred=p.download(u),p.download(v)
    o=p.noaa_bundle(st,raw,pred,start,end,end,product='hourly_height',interval='h',sources=[p.source(u,raw),p.source(v,pred)])
    p.save('historical',o,p.DATA/'latest');print('Historical',len(o['obs']),len(o['pred']))
    print(p.refresh(reference=True,names=['psmsl']))
if __name__=='__main__':main()

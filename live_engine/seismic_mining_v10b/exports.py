"""Static Google Earth KMZ; no session/private files or source allegations."""
import io
import zipfile
import xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
import numpy as np
from .evidence import historical_pair
from .response import corrected_velocity
from .ui import MODULES
from live_engine.seismic_mining.exports import doc,el,point,xml
from live_engine.seismic_mining.records import bulletin,historical
def public_kmz():
    root,d=doc("SEISMIC-MINING-V1.0B | Regional evidence integration","Static research overview. No private records, verified mining source, or live calculations.")
    chart=None
    for i,title in enumerate(MODULES,16):
        folder=el(d,"Folder");el(folder,"name",f"SM{i:03d} {title}");el(folder,"description","See Streamlit for authorized session intake. This folder does not contain independently authenticated local evidence.");el(folder,"visibility","1" if i in (16,23,25) else "0")
        if i==20:
            s,inv=historical_pair();t=s[0];v,meta=corrected_velocity(t,inv,(.03,.05,7.,9.))
            f,(a,b)=plt.subplots(2,1,figsize=(8,4.5),sharex=True);x=np.arange(t.stats.npts)/t.stats.sampling_rate
            a.plot(x,t.data,lw=.7);a.set(ylabel="Raw samples")
            b.plot(x,v.data,lw=.7,color="#21897d");b.set(ylabel="Nominal m/s",xlabel="Seconds from trace start")
            f.suptitle("Historical ANMO 2025 • not regional event evidence");f.tight_layout();buf=io.BytesIO();f.savefig(buf,format="png",dpi=130);plt.close(f);chart=buf.getvalue()
            o=el(folder,"ScreenOverlay");el(o,"name","Historical response correction");el(o,"visibility","0");icon=el(o,"Icon");el(icon,"href","charts/response.png");el(o,"overlayXY",x="0",y="1",xunits="fraction",yunits="fraction");el(o,"screenXY",x=".02",y=".98",xunits="fraction",yunits="fraction");el(o,"size",x=".55",y="0",xunits="fraction",yunits="pixels")
        if i==23:
            _,rows=historical()
            for r in rows:point(folder,"USGS "+r["id"],f"Provider archive; reported magnitude {r['mag']}, depth {r['depth_km']} km",r["lon"],r["lat"])
        if i==25:
            r=bulletin()[0];point(folder,"User-reported regional event (unverified)","User claim; physical source not established. No mining sites or activity records in this KMZ.",r["longitude"],r["latitude"])
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("doc.kml",xml(root));z.writestr("charts/response.png",chart)
    return b.getvalue()

"""Build deterministic synthetic GRIB1 and GRIB2, never real CAMS weather."""
from pathlib import Path
import numpy as np
import eccodes as ec
from live_engine.cams_catalog import SPECIES
ROOT=Path(__file__).resolve().parents[1]
def make(path,edition=1,ids=None,mixed=False,negative=False):
    # 5° cell center grid (test coverage only) with fabricated mathematical patterns.
    ids=ids or list(SPECIES)
    x=np.arange(2.5,360,5);y=np.arange(87.5,-90,-5)
    xx,yy=np.meshgrid(x,y)
    wave=0.4+0.3*np.cos(np.deg2rad(xx))*np.cos(np.deg2rad(yy))
    values={"pm25":(10+55*wave)*1e-9,"pm10":(20+90*wave)*1e-9,
        "ozone_column":(3500+5000*wave)*1e-6,"co_column":(200+800*wave)*1e-6,
        "no2_column":(1+20*wave)*1e-6,"so2_column":(.2+8*wave)*1e-6,"aod550":.05+1.6*wave}
    with Path(path).open("wb") as f:
        for i,k in enumerate(ids):
            g=ec.codes_grib_new_from_samples(f"GRIB{edition}")
            try:
                for name,val in {"centre":"ecmf","paramId":SPECIES[k].param_id,
                    "typeOfLevel":"surface","level":0,"dataDate":20000101,"dataTime":0,
                    "stepType":"instant","stepRange":"12" if not mixed or i==0 else "13",
                    "gridType":"regular_ll","Ni":len(x),"Nj":len(y),
                    "latitudeOfFirstGridPointInDegrees":float(y[0]),"latitudeOfLastGridPointInDegrees":float(y[-1]),
                    "longitudeOfFirstGridPointInDegrees":float(x[0]),"longitudeOfLastGridPointInDegrees":float(x[-1]),
                    "iDirectionIncrementInDegrees":5.0,"jDirectionIncrementInDegrees":5.0,
                    "iScansNegatively":0,"jScansPositively":0,"bitsPerValue":24}.items():
                    ec.codes_set(g,name,val)
                a=values[k].copy()
                if negative and i==0:a[0,0]=-1e-8
                ec.codes_set_values(g,a.ravel())
                ec.codes_write(g,f)
            finally:ec.codes_release(g)
if __name__=="__main__":
    for ed in (1,2):
        p=ROOT/"fixtures"/f"cams_composition_synthetic.grib{ed}"
        make(p,ed)
        print(p)

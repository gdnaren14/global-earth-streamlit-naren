"""Generate non-provider synthetic CAMS-parameter GRIB fixture for regression only."""
import numpy as np,eccodes as e
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"fixtures/cams_synthetic.grib2"
with p.open("wb") as f:
    for pid,val in [(210073,2.5e-8),(210074,4e-8)]:
        g=e.codes_grib_new_from_samples("regular_ll_sfc_grib2")
        try:
            for k,v in [("centre","ecmf"),("paramId",pid),("dataDate",20261214),
                        ("dataTime",0),("forecastTime",0),("Ni",72),("Nj",37),
                        ("latitudeOfFirstGridPointInDegrees",90.0),("latitudeOfLastGridPointInDegrees",-90.0),
                        ("longitudeOfFirstGridPointInDegrees",0.0),("longitudeOfLastGridPointInDegrees",355.0),
                        ("iDirectionIncrementInDegrees",5.0),("jDirectionIncrementInDegrees",5.0),
                        ("jScansPositively",0)]:
                e.codes_set(g,k,v)
            e.codes_set_values(g,np.full(72*37,val));e.codes_write(g,f)
        finally:e.codes_release(g)
print(p)

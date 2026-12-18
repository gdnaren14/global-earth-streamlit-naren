"""Select NOAA GFS atmosphere + diagnostics + wave from one UTC cycle."""
from datetime import timedelta
from pathlib import Path
from ._core import noaa,decode
def fetch_cycle(cycle,work,lead=0,resolution=1):
    run=noaa.cycle_parse(cycle);valid=run+timedelta(hours=lead);out={}
    for product in ("atmos","extras","wave"):
        path=Path(work)/f"{cycle}_{lead:03d}_{product}.grib2"
        info=noaa.download(cycle,lead,product,path)
        out.update(decode.decode_grib(path,product,resolution,info["url"],run.isoformat(),valid.isoformat()))
    return out
def fetch_latest(work,resolution=1):
    errors=[]
    for cycle in noaa.latest_candidates(count=3):
        try:return fetch_cycle(cycle,work,resolution=resolution)
        except Exception as e:errors.append(f"{cycle}: {e}")
    raise RuntimeError("; ".join(errors))

def fetch_atmos_cycle(cycle,work,lead=0,resolution=1):
    """Coherent wind/temperature subset only; never claims wave/diagnostics."""
    run=noaa.cycle_parse(cycle);valid=run+timedelta(hours=lead)
    path=Path(work)/f"{cycle}_{lead:03d}_atmos.grib2"
    info=noaa.download(cycle,lead,"atmos",path)
    return decode.decode_grib(path,"atmos",resolution,info["url"],run.isoformat(),valid.isoformat())

"""Import authorized rectilinear, single-time, surface current NetCDF."""
from ._core.decode import decode_netcdf
from ._core.store import publish,manifest
from .marine_catalog import OCEAN_FIELDS,LEGACY_FIELDS
def import_netcdf(path,root,run_time,valid_time,u="uo",v="vo",resolution=1):
    if any(k in manifest(root)["layers"] for k in OCEAN_FIELDS if k not in LEGACY_FIELDS):raise ValueError("Full marine batch exists; use import-marine to maintain coherence")
    return publish(root,decode_netcdf(path,"ocean",{"ocean_u":u,"ocean_v":v},
                   resolution=resolution,run_time=run_time,valid_time=valid_time))

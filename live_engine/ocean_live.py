"""Import authorized rectilinear, single-time, surface current NetCDF."""
from ._core.decode import decode_netcdf
from ._core.store import publish
def import_netcdf(path,root,run_time,valid_time,u="uo",v="vo",resolution=1):
    return publish(root,decode_netcdf(path,"ocean",{"ocean_u":u,"ocean_v":v},
                   resolution=resolution,run_time=run_time,valid_time=valid_time))

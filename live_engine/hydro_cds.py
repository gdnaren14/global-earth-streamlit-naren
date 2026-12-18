"""Optional authenticated CDS/EWDS request. No credentials in code or config files."""
import json,tempfile,os
from pathlib import Path
from datetime import timedelta
from . import hydro_catalog as H
from .hydro_import import read_netcdf,publish_hydro
DATASETS={"era5_land":"reanalysis-era5-land","glofas":"cems-glofas-historical"}
ERA_VARS=["total_precipitation","volumetric_soil_water_layer_1","surface_runoff","snow_cover","snow_depth_water_equivalent","total_evaporation"]
# CDS snow_depth_water_equivalent is sd, distinct from physical snow depth.
def era5_daily_request(day):
    a=H.t(str(day)+"T00:00:00Z");b=a+timedelta(days=1)
    return {"variable":ERA_VARS,"year":[str(b.year)],"month":[f"{b.month:02d}"],"day":[f"{b.day:02d}"],"time":["00:00"],"data_format":"netcdf","download_format":"unarchived"},H.z(a),H.z(b)
def retrieve(source,request,dest,start,end,root,fields,resolution=1,client=None):
    if source not in DATASETS:raise ValueError("Unsupported CDS/EWDS product")
    if client is None:
        import cdsapi
        # Select the appropriate CDS/EWDS URL and token in your environment or .cdsapirc.
        kwargs={}
        if os.getenv("CDSAPI_URL"):kwargs["url"]=os.environ["CDSAPI_URL"]
        if os.getenv("CDSAPI_KEY"):kwargs["key"]=os.environ["CDSAPI_KEY"]
        client=cdsapi.Client(**kwargs)
    p=Path(dest);p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=p.parent,prefix=".hydro-") as tmp:
        raw=Path(tmp)/"provider.nc"
        client.retrieve(DATASETS[source],request).download(str(raw))
        fs=read_netcdf(raw,source,fields,start,end,resolution=resolution,processing="Authenticated CDS/EWDS API retrieval; selected source slice")
        os.replace(raw,p)
        for s in fs.values():s.meta["raw_filename"]=p.name
        return publish_hydro(root,fs)

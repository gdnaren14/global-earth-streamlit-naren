"""Decode rectilinear gridded fields; reject mismatched time, level, shape and units."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import numpy as np
from .grid import snapshot,aligned_wind,sha256,utc_now,iso

PRODUCTS={"atmos":("NOAA NCEP GFS","GFS 0.25-degree atmosphere"),
          "extras":("NOAA NCEP GFS","GFS 0.25-degree atmosphere diagnostics"),
          "ocean":("Copernicus Marine or authorized provider","User-selected global ocean current NetCDF"),
          "wave":("NOAA NCEP GFS-Wave","GFS-Wave global 0.25-degree"),
          "cams":("Copernicus Atmosphere Monitoring Service (CAMS), ECMWF",
                  "CAMS global atmospheric composition forecasts")}
EXPECTED={"atmos":{"u10","v10","temperature"},"wave":{"wave"},"extras":{"rainfall","clouds","pressure"},"ocean":{"ocean_u","ocean_v"},"cams":{"pm25","pm10"}}

def classify(product,short,pid,level_type,level):
    short=str(short).lower()
    if product=="atmos" and level_type=="heightAboveGround":
        if level==10 and short in ("10u","u","ugrd"):return "u10"
        if level==10 and short in ("10v","v","vgrd"):return "v10"
        if level==2 and short in ("2t","t","tmp"):return "temperature"
    if product=="extras":
        if short=="prate" and level_type=="surface":return "rainfall"
        if short in ("tcc","tcdc") and level_type in ("entireAtmosphere","atmosphere","atmosphereSingleLayer"):return "clouds"
        if short in ("msl","prmsl") and level_type=="meanSea":return "pressure"
    if product=="wave" and short in ("swh","htsgw") and level_type in ("surface","meanSea"):
        return "wave"
    if product=="cams" and level_type=="surface":
        if pid==210073 or short=="pm2p5":return "pm25"
        if pid==210074 or short=="pm10":return "pm10"
    return None

def grib_date(date,hhmm):
    return datetime.strptime(f"{int(date):08d}{int(hhmm):04d}","%Y%m%d%H%M").replace(tzinfo=timezone.utc).isoformat()

def matrix(lons,lats,values):
    lon=np.asarray(lons,float);lat=np.asarray(lats,float);val=np.asarray(values,float)
    if lon.shape!=lat.shape or lon.shape!=val.shape or lon.ndim!=1 or len(lon)>4_000_000:
        raise ValueError("Unsupported GRIB coordinate arrays")
    x,ix=np.unique(np.round(lon,6),return_inverse=True)
    y,iy=np.unique(np.round(lat,6),return_inverse=True)
    if len(x)*len(y)!=len(val):raise ValueError("Non-rectangular GRIB grid")
    index=iy*len(x)+ix
    if len(np.unique(index))!=len(index):raise ValueError("Duplicate GRIB grid points")
    a=np.empty((len(y),len(x)),dtype=float);a[iy,ix]=val
    return x,y,a

def decode_grib(path,product,resolution=1.0,source_url=None,
                expected_run=None,expected_valid=None,kind="model"):
    import eccodes as ec
    if product not in EXPECTED:raise ValueError("Unknown product")
    path=Path(path)
    if path.stat().st_size>500*1024*1024:raise ValueError("GRIB file exceeds 500 MB import budget")
    digest=sha256(path);source,label=PRODUCTS[product];out={}
    with open(path,"rb") as f:
        while (g:=ec.codes_grib_new_from_file(f)) is not None:
            try:
                def get(k,default=None):
                    try:return ec.codes_get(g,k)
                    except ec.CodesInternalError:return default
                short=get("shortName");pid=get("paramId");lev=get("typeOfLevel");level=get("level")
                field=classify(product,short,pid,lev,level)
                if field is None:continue
                if field in out:raise ValueError(f"Multiple {field} messages: select one cycle/lead")
                if get("gridType")!="regular_ll":raise ValueError("Only regular latitude/longitude GRIB supported")
                run=iso(grib_date(get("dataDate"),get("dataTime")))
                valid=iso(grib_date(get("validityDate"),get("validityTime")))
                if expected_run and run!=iso(expected_run):raise ValueError("Unexpected GRIB run time")
                if expected_valid and valid!=iso(expected_valid):raise ValueError("Unexpected GRIB valid time")
                values=np.array(ec.codes_get_array(g,"values"),float)
                if get("bitmapPresent",0):
                    bitmap=np.asarray(ec.codes_get_array(g,"bitmap"),bool)
                    values[~bitmap]=np.nan
                missing=get("missingValue")
                if missing is not None and get("numberOfMissing",0):
                    values[values==float(missing)]=np.nan
                x,y,a=matrix(ec.codes_get_array(g,"longitudes"),ec.codes_get_array(g,"latitudes"),values)
                meta={"kind":kind,"source":source if kind=="model" else "Synthetic GRIB regression fixture",
                      "product":label,"source_url":source_url or None,"raw_sha256":digest,
                      "raw_filename":path.name,"retrieved_at":utc_now(),"run_time":run,"valid_time":valid,
                      "native_shape":[len(y),len(x)],"native_spacing_deg":[float(np.diff(y).mean()),float(np.diff(x).mean())],
                      "native_variable":str(short),"level":f"{lev}:{level}"}
                out[field]=snapshot(field,x,y,a,get("units"),meta,resolution)
            finally:ec.codes_release(g)
    return complete(product,out)

def complete(product,out):
    if set(out)!=EXPECTED[product]:raise ValueError(f"Missing fields: {sorted(EXPECTED[product]-set(out))}")
    if len({(s.meta["run_time"],s.meta["valid_time"]) for s in out.values()})!=1:
        raise ValueError("Mixed model times in input")
    if product=="atmos":out["wind"]=aligned_wind(out["u10"],out["v10"])
    if product=="ocean":
        from ..vector_field import merge_components
        out["ocean_speed"]=merge_components(out["ocean_u"],out["ocean_v"],"ocean_speed")
    return out

def decode_netcdf(path,product,variables,resolution=1.0,kind="model",run_time=None,valid_time=None):
    """Import preselected 2D fields; require explicit mapping, units and time provenance."""
    import xarray as xr
    path=Path(path)
    if path.stat().st_size>500*1024*1024:raise ValueError("NetCDF file exceeds import budget")
    source,label=PRODUCTS[product];out={};digest=sha256(path)
    if set(variables)!=EXPECTED[product]:raise ValueError("Explicit mapping required for every expected field")
    with xr.open_dataset(path,decode_times=True) as ds:
        def coord_time(keys):
            for k in keys:
                if k in ds.coords and ds[k].size==1:
                    t=ds[k].values.reshape(-1)[0]
                    if np.issubdtype(type(t),np.datetime64):
                        return iso(np.datetime_as_string(t,unit="s")+"Z")
            return None
        actual_valid=coord_time(["valid_time"])
        actual_run=coord_time(["forecast_reference_time","run_time"])
        # For preselected files time alone may mean valid OR init; explicit UTC times required
        # if dedicated forecast metadata absent, and a singleton time must match one of them.
        run=iso(run_time) if run_time else actual_run
        valid=iso(valid_time) if valid_time else actual_valid
        if not run or not valid:raise ValueError("Supply UTC --run-time and --valid-time or dedicated coordinates")
        if (actual_run and run!=actual_run) or (actual_valid and valid!=actual_valid):
            raise ValueError("Explicit time disagrees with NetCDF metadata")
        time=coord_time(["time"])
        if time and time not in (run,valid):raise ValueError("Time coordinate does not match requested times")
        for field,var in variables.items():
            da=ds[var]
            # Caller must preselect a scalar time/vertical level using original metadata.
            da=da.squeeze(drop=True)
            names=({"latitude","longitude"} if {"latitude","longitude"}<=set(da.dims)
                   else {"lat","lon"})
            if set(da.dims)!=names:raise ValueError("Select one time and level, use rectilinear lat/lon")
            yname,xname=("latitude","longitude") if "latitude" in names else ("lat","lon")
            da=da.transpose(yname,xname)
            x=np.asarray(da[xname]);y=np.asarray(da[yname])
            meta={"kind":kind,"source":source if kind=="model" else "Synthetic NetCDF regression fixture",
                  "product":label,"source_url":None,"raw_sha256":digest,"raw_filename":path.name,
                  "retrieved_at":utc_now(),"run_time":run,"valid_time":valid,"native_shape":[len(y),len(x)],
                  "native_variable":var,"level":"user-preselected; verify provider height/surface metadata"}
            out[field]=snapshot(field,x,y,da.values,da.attrs.get("units",""),meta,resolution)
    return complete(product,out)

"""Hydrological layer contracts, provider catalogue and scientific interpretation."""
from dataclasses import dataclass
from datetime import datetime,timedelta
import numpy as np,re
@dataclass(frozen=True)
class Field:
    unit:str; label:str; semantics:str; limits:tuple; valid:tuple; note:str
FIELDS={
"hydro_precip_rate":Field("mm/h","Instantaneous precipitation rate","instant",(0,20),(0,None),"Model rate at the timestamp; not an accumulated amount."),
"hydro_total_precip":Field("mm","Interval precipitation accumulation","interval_total",(0,100),(0,None),"Total depth over the stated interval; not instantaneous intensity."),
"hydro_soil_moisture":Field("m³/m³","Near-surface volumetric soil moisture","instant_or_mean",(0,.6),(0,1),"Depth and measurement/model convention depend on provider; not a soil saturation percentage."),
"hydro_runoff":Field("mm","Surface runoff accumulation","interval_total",(0,30),(0,None),"Surface runoff water depth over the stated interval; not river discharge."),
"hydro_discharge":Field("m³/s","River discharge","interval_mean",(0,5000),(0,None),"Nearest sampled river-grid discharge, not grid-area average or sum over a basin."),
"hydro_flood_fraction":Field("%","Mapped inundation area fraction","interval_observation",(0,100),(0,100),"Fraction of evaluated grid area classified inundated. Unobserved cells are missing, not dry; not a flood warning."),
"hydro_snow_cover":Field("%","Snow-covered area fraction","instant_or_mean",(0,100),(0,100),"Percentage of grid area covered by snow; not snow depth."),
"hydro_swe":Field("mm","Snow water equivalent","instant_or_mean",(0,500),(0,None),"Liquid-water equivalent of snowpack; not physical snow depth."),
"hydro_et":Field("mm","Net evapotranspiration depth (upward positive)","interval_total",(-5,20),(None,None),"Signed net upward evaporative water flux; negative values can represent deposition/condensation."),
"hydro_drought_z":Field("1","Monthly precipitation standardized anomaly","monthly_anomaly",(-3,3),(None,None),"Same-calendar-month mean/sample-standard-deviation z score; not a fitted SPI or operational drought category."),
"hydro_groundwater_anomaly":Field("mm","Groundwater storage anomaly","monthly_anomaly",(-150,150),(None,None),"Groundwater-specific equivalent-water thickness anomaly against documented baseline; not total terrestrial water storage or water-table depth."),
}
HYDRO_FIELDS=tuple(FIELDS)
# source: (product label, landing URL, kind, native/harmonized mapping field -> exact variable aliases)
SOURCES={
"era5_land":("ERA5-Land hourly reanalysis","https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land","model",{
"hydro_total_precip":("tp","total_precipitation"),"hydro_soil_moisture":("swvl1","volumetric_soil_water_layer_1"),"hydro_runoff":("sro","surface_runoff"),"hydro_snow_cover":("snowc","snow_cover"),"hydro_swe":("sd","snow_depth_water_equivalent"),"hydro_et":("e","total_evaporation")}),
"glofas":("GloFAS daily historical discharge reanalysis","https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical","model",{"hydro_discharge":("dis24","river_discharge_in_the_last_24_hours")}),
"imerg_daily":("GPM IMERG daily precipitation (harmonized)","https://gpm.nasa.gov/data/directory","observation",{"hydro_total_precip":("precipitation","precipitation_total")}),
"smap":("SMAP near-surface soil moisture (harmonized)","https://nsidc.org/data/spl3smp","observation",{"hydro_soil_moisture":("soil_moisture",)}),
"modis":("MODIS snow-cover fraction (harmonized)","https://nsidc.org/data/modis","observation",{"hydro_snow_cover":("snow_cover_fraction",)}),
"gfm":("CEMS flood monitoring inundation fraction (harmonized)","https://global-flood.emergency.copernicus.eu/","observation",{"hydro_flood_fraction":("flood_fraction",)}),
"groundwater":("Groundwater-specific GRACE-informed or authorized model anomaly (harmonized)","https://earthdata.nasa.gov/","model",{"hydro_groundwater_anomaly":("groundwater_storage_anomaly",)}),
"monthly_precip":("Provider-prepared monthly precipitation amount","https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land","model",{"hydro_total_precip":("precipitation_total",)}),
"noaa_gfs":("NOAA GFS atmosphere","https://registry.opendata.aws/noaa-gfs-bdp-pds/","model",{"hydro_precip_rate":("prate",),"hydro_total_precip":("tp","apcp")}),
}
DIRECT={"era5_land","glofas"}
HARMONIZED={"imerg_daily","smap","modis","gfm","groundwater","monthly_precip"}
def t(s):
    d=datetime.fromisoformat(str(s).replace("Z","+00:00"))
    if d.utcoffset()!=timedelta(0):raise ValueError("Explicit UTC timestamp required")
    return d
def z(d):return d.isoformat().replace("+00:00","Z")
def month_end(start):
    return start.replace(year=start.year+(start.month==12),month=1 if start.month==12 else start.month+1,day=1)
def is_month(a,b):return a.day==1 and a.hour==a.minute==a.second==a.microsecond==0 and b==month_end(a)
def normalized_unit(u):return str(u).strip().lower().replace(" ","").replace("**","^").replace("−","-").replace("³","3").replace("²","2")
def convert(field,values,unit,source_id,period_hours=None):
    u=normalized_unit(unit);a=np.array(values,dtype=float,copy=True)
    if field=="hydro_precip_rate":
        if u in ("kgm^-2s^-1","kgm-2s-1","kg/m^2/s","kg/m2/s"):a*=3600
        elif u not in ("mm/h","mmh-1","mmh^-1"):raise ValueError("Expected precipitation rate units")
    elif field in ("hydro_total_precip","hydro_runoff","hydro_swe","hydro_et","hydro_groundwater_anomaly"):
        if u in ("m","meter","metre","mofwaterequivalent","mofwater"):a*=1000
        elif u in ("kgm^-2","kgm-2","kg/m^2","kg/m2","mm"):pass
        elif field=="hydro_total_precip" and source_id=="imerg_daily" and period_hours==24 and u in ("mm/day","mmd-1","mmd^-1","mmday-1","mmday^-1"):pass # daily amount = daily-average rate times 1 day
        else:raise ValueError("Expected water-depth/mass-per-area units, not rate")
        if field=="hydro_et" and source_id=="era5_land":a=-a # ECMWF upward flux negative
    elif field=="hydro_soil_moisture":
        if u not in ("m3/m3","m^3/m^3","m3m-3","m^3m^-3","1","fraction","dimensionless"):raise ValueError("Expected volumetric water fraction")
    elif field in ("hydro_flood_fraction","hydro_snow_cover"):
        if u in ("1","fraction","dimensionless","(0-1)","0-1"):a*=100
        elif u not in ("%","percent","percentage"):raise ValueError("Expected fraction or percent")
    elif field=="hydro_discharge":
        if u not in ("m3/s","m^3/s","m3s-1","m^3s^-1"):raise ValueError("Expected m³/s")
    elif field=="hydro_drought_z":
        if u not in ("1","dimensionless"):raise ValueError("Expected dimensionless z score")
    else:raise ValueError("Unknown hydrology field")
    return a
def validate_meta(field,meta):
    f=FIELDS[field];kind=meta["kind"];sid=meta.get("hydro_source_id")
    for k in ("period_start","period_end","source_time","time_reference","source_digest_scope","provider_product_id","provenance_note"):
        if not meta.get(k):raise ValueError("Missing hydrology metadata: "+k)
    a,b,v=t(meta["period_start"]),t(meta["period_end"]),t(meta["source_time"])
    sem=meta.get("time_semantics");ref=meta["time_reference"]
    if t(meta["valid_time"])!=b or b<a or ref not in ("start","end","center") or v!={"start":a,"end":b,"center":a+(b-a)/2}[ref]:raise ValueError("Invalid interval/time reference")
    allowed={"instant_or_mean":{"instant","interval_mean"},"monthly_anomaly":{"monthly_anomaly"},"interval_observation":{"interval_observation"}}
    if sem not in allowed.get(f.semantics,{f.semantics}) or (sem=="instant")!=(a==b):raise ValueError("Invalid quantity time semantics")
    if sem=="monthly_anomaly" and not is_month(a,b):raise ValueError("Monthly anomaly must cover exactly one calendar month")
    if meta.get("run_time") and t(meta["run_time"])>b:raise ValueError("Run after valid time")
    if not re.fullmatch("[0-9a-f]{64}",str(meta.get("raw_sha256",""))):raise ValueError("Missing source SHA-256")
    if kind=="synthetic":
        if sid!="synthetic":raise ValueError("Synthetic source must be explicit")
    elif sid=="derived_z":
        if field!="hydro_drought_z" or kind not in ("model","observation") or len(meta.get("baseline_years",[]))<30:raise ValueError("Invalid drought baseline provenance")
    elif sid=="derived_accum":
        if field!="hydro_total_precip" or kind not in ("model","observation") or not meta.get("components"):raise ValueError("Missing accumulation provenance")
    elif sid not in SOURCES or kind!=SOURCES[sid][2] or field not in SOURCES[sid][3]:raise ValueError("Provider/kind/field mismatch")
    if sid=="era5_land":
        if sem=="interval_total" and (b-a!=timedelta(days=1) or b.hour or b.minute or b.second or ref!="end"):raise ValueError("ERA5-Land daily accumulation ends next 00 UTC")
        if field in ("hydro_soil_moisture","hydro_snow_cover","hydro_swe") and sem!="instant":raise ValueError("ERA5-Land instantaneous state required")
    if sid=="glofas" and (b-a!=timedelta(days=1) or ref!="end" or b.hour or b.minute or b.second):raise ValueError("GloFAS last-24-hour mean end timestamp expected")
    if sid=="imerg_daily" and (b-a!=timedelta(days=1) or a.hour or a.minute or a.second):raise ValueError("IMERG daily UTC period required")
    if sid=="monthly_precip" and not is_month(a,b):raise ValueError("Explicit calendar-month totals required")
    if field=="hydro_groundwater_anomaly" and not meta.get("anomaly_baseline"):raise ValueError("Groundwater-specific baseline required")
    if field=="hydro_soil_moisture" and not meta.get("soil_depth"):raise ValueError("Soil depth convention required")
    if field=="hydro_flood_fraction" and not meta.get("quality_mask_note"):raise ValueError("Document valid coverage/unknown mask")
def validate_values(field,a):
    lo,hi=FIELDS[field].valid
    if lo is not None and np.nanmin(a)<lo-1e-7:raise ValueError("Value below physical range")
    if hi is not None and np.nanmax(a)>hi+1e-7:raise ValueError("Value above physical range")

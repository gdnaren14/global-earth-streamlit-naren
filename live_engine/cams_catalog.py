"""CAMS ADS global composition single-level catalogue, not surface gas concentrations.

ECMWF documentation:
https://confluence.ecmwf.int/pages/viewpage.action?pageId=673323626
"""
from dataclasses import dataclass
@dataclass(frozen=True)
class Species:
    ads_name:str
    param_id:int
    short_name:str
    units:str
    label:str
    quantity:str
    display_min:float
    display_max:float

SPECIES={
 "pm25":Species("particulate_matter_2.5um",210073,"pm2p5","µg/m³","Near-surface PM2.5","volume mass concentration",0,150),
 "pm10":Species("particulate_matter_10um",210074,"pm10","µg/m³","Near-surface PM10","volume mass concentration",0,250),
 "ozone_column":Species("total_column_ozone",210206,"gtco3","mg/m²","Total-column ozone","column mass per unit area",2000,12000),
 "co_column":Species("total_column_carbon_monoxide",210127,"tcco","mg/m²","Total-column carbon monoxide","column mass per unit area",0,3000),
 "no2_column":Species("total_column_nitrogen_dioxide",210125,"tcno2","mg/m²","Total-column nitrogen dioxide","column mass per unit area",0,30),
 "so2_column":Species("total_column_sulphur_dioxide",210126,"tcso2","mg/m²","Total-column sulphur dioxide","column mass per unit area",0,30),
 "aod550":Species("total_aerosol_optical_depth_550nm",210207,"aod550","1","Aerosol optical depth at 550 nm","dimensionless optical depth",0,2),
}
PM_FIELDS=("pm25","pm10")
COLUMN_FIELDS=tuple(k for k in SPECIES if k.endswith("_column"))
COMPOSITION_FIELDS=tuple(SPECIES)
BY_ID={v.param_id:k for k,v in SPECIES.items()}
BY_ADS_NAME={v.ads_name:k for k,v in SPECIES.items()}
DATASET="cams-global-atmospheric-composition-forecasts"
SOURCE="https://ads.atmosphere.copernicus.eu/datasets/"+DATASET
CAMS_PRODUCT="CAMS global atmospheric composition forecasts"
def description(field):
    s=SPECIES[field]
    if field in PM_FIELDS:return "Modelled near-surface particulate mass concentration. Not AQI or personal exposure."
    if field in COLUMN_FIELDS:return "Vertically integrated mass through the atmospheric column. Not a ground-level concentration or exposure estimate."
    return "Column-integrated aerosol extinction at 550 nm. Dimensionless, not particulate mass concentration or AQI."

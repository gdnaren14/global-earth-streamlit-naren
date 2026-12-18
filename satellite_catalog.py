"""Satellite browse products. These are styled rasters, not scientific arrays."""
from dataclasses import dataclass

WMS = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
WMTS = "https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/1.0.0/WMTSCapabilities.xml"
DOCS = "https://nasa-gibs.github.io/gibs-api-docs/access-basics/"
WORLDVIEW = "https://worldview.earthdata.nasa.gov/"
@dataclass(frozen=True)
class Product:
    key: str
    title: str
    layer: str
    cadence: str
    limitation: str
    category: str = "satellite browse imagery"
    explicit_time: bool = False

PRODUCTS = {p.key:p for p in [
    Product("true_color","True-colour Earth","VIIRS_NOAA20_CorrectedReflectance_TrueColor","daily","Daylight swaths, clouds and missing coverage; not a seamless instant photograph."),
    Product("infrared","Infrared clouds — GOES East","GOES-East_ABI_Band13_Clean_Infrared","10-minute nominal","Regional disk (Americas/Atlantic); thermal brightness imagery, not a global cloud-temperature field."),
    Product("water_vapor","Atmospheric water vapour","MODIS_Aqua_Water_Vapor_5km_Day","daily","Daytime retrieval; unavailable pixels are not zero humidity."),
    Product("land_temperature","Land surface temperature","VIIRS_NOAA20_Land_Surface_Temp_Day","daily","Clear-sky skin temperature, not 2 m air temperature."),
    Product("sea_temperature","Sea surface temperature","GHRSST_L4_MUR25_Sea_Surface_Temperature","daily","Level-4 blended analysis, not a single satellite observation.","satellite-derived analysis browse"),
    Product("ndvi","Vegetation NDVI","VIIRS_NOAA20_NDVI_8Day","8-day rolling composite, daily publication","Composite vegetation index; not an instantaneous vegetation measurement."),
    Product("fires","Thermal anomalies and fires","VIIRS_NOAA20_Thermal_Anomalies_375m_All","daily requested","Rasterized symbols, not fire perimeter, counts or exact hotspot coordinates. Time domain may be absent; date then only requested, not verified.",explicit_time=True),
    Product("aod","Aerosol optical depth","MODIS_Aqua_Aerosol_Optical_Depth_3km","daily","Column optical depth, not surface PM2.5."),
    Product("dust","Atmospheric dust score","AIRS_L2_Dust_Score_Day","daily","Dust-detection score, not dust mass concentration."),
    Product("cyclone","Cyclone cloud view — Himawari","Himawari_AHI_Band13_Clean_Infrared","10-minute nominal","Asia-Pacific disk only. Cloud structure is not a storm track or intensity forecast."),
    Product("snow","Snow cover","MODIS_Aqua_L3_NDSI_Snow_Cover_Daily","daily","Optical snow detection; cloud/quality gaps remain."),
    Product("sea_ice","Sea ice","VIIRS_NOAA20_L3_Sea_Ice_Daily","daily","Satellite-derived sea ice browse product; no navigation guarantees."),
    Product("night","Nighttime Earth","VIIRS_NOAA20_DayNightBand","daily","Low-light radiance including moonlight and clouds, not just city lights."),
    Product("black_marble","Black Marble historical lights","VIIRS_Black_Marble","fixed historical composites","Historic composite, never a live nighttime observation."),
    Product("ozone","Total column ozone","OMI_Ozone_DOAS_Total_Column","daily","Column ozone, not near-ground ozone/AQI."),
    Product("chlorophyll","Ocean chlorophyll-a","OCI_PACE_Chlorophyll_a","daily","Ocean-colour retrieval; clouds, sun glint and screening limit coverage."),
]}

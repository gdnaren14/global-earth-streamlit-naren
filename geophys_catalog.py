"""Provider catalogue: explicit observations, published models and reference data."""
from dataclasses import dataclass
from urllib.parse import urlencode,quote

@dataclass(frozen=True)
class Product:
    title: str
    source: str
    kind: str
    urls: tuple[str,...]
    note: str

SWPC="https://services.swpc.noaa.gov"
GVP="https://webservices.volcano.si.edu/geoserver/GVP-VOTW/wfs?"+urlencode({
    "service":"WFS","version":"1.0.0","request":"GetFeature",
    "typeName":"GVP-VOTW:Smithsonian_VOTW_Holocene_Volcanoes",
    "outputFormat":"application/json","srsName":"EPSG:4326","maxFeatures":3000,
    "propertyName":"GeoLocation,Volcano_Number,Volcano_Name,Primary_Volcano_Type,Last_Eruption_Year,Country,Elevation,Latitude,Longitude"})
RELIEF_QUERY=quote("altitude[0:120:10800][0:120:21600]",safe=":")
PB="https://raw.githubusercontent.com/fraxen/tectonicplates/master/"
CATALOG={
"earthquakes":Product("USGS earthquakes — past 7-day catalogue","USGS","observations",(
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_week.geojson",),
    "Preliminary/revised reported earthquakes; catalogue incompleteness varies by region, magnitude and detection network. Not a prediction."),
"plates":Product("PB2002 tectonic boundaries","Peter Bird (2003); Hugo Ahlenius/Nordpil (GeoJSON conversion); ODC-BY 1.0","reference",(
    PB+"GeoJSON/PB2002_boundaries.json",),
    "Static 2003 plate model, not a live fault map. DOI 10.1029/2001GC000252; https://opendatacommons.org/licenses/by/1.0/"),
"volcanoes":Product("Holocene volcano catalogue","Smithsonian Global Volcanism Program, Volcanoes of the World","reference",(GVP,),
    "Holocene volcano locations; a catalogue entry does not indicate an ongoing eruption, alert level, or current activity. GVP database citation: https://doi.org/10.5479/si.GVP.VOTW5-2026.5.4"),
"kp":Product("Planetary Kp index","NOAA SWPC","provider_estimate",(SWPC+"/products/noaa-planetary-k-index.json",),
    "Global three-hour estimated index, dimensionless; not local magnetic field readings or a forecast."),
"wind":Product("Upstream solar-wind plasma","NOAA SWPC RTSW","observations",(SWPC+"/json/rtsw/rtsw_wind_1m.json",),
    "Active provider-selected spacecraft records; speed km/s, density cm⁻³, temperature K. Missing values remain missing; quality flags retained. Not terrestrial wind."),
"mag":Product("Upstream interplanetary magnetic field","NOAA SWPC RTSW","observations",(SWPC+"/json/rtsw/rtsw_mag_1m.json",),
    "Active provider-selected spacecraft records; Bt and GSM Bz in nT; not Earth's surface magnetic field. Missing values remain missing."),
"aurora":Product("OVATION aurora forecast","NOAA SWPC OVATION","provider_forecast",(SWPC+"/json/ovation_aurora_latest.json",),
    "Provider OVATION 0–100 auroral model values on the geographic grid, not observed lights or site-specific guaranteed viewing probability. Observation and forecast timestamps retained."),
"tec":Product("GloTEC total electron content","NOAA SWPC GloTEC","provider_assimilation",(SWPC+"/products/glotec/geojson_2d_urt.json",),
    "Assimilated TEC in TECU (10¹⁶ electrons/m²). Missing retrieval remains unavailable; not a GNSS correction or warning service."),
"relief":Product("ETOPO1 ice-surface elevation and bathymetry","NOAA NGDC ETOPO1, DOI 10.7289/V5C8276M","reference",(
    "https://oceanwatch.aoml.noaa.gov/erddap/griddap/etopo180.csv?"+RELIEF_QUERY,
    "https://data.pmel.noaa.gov/socat/erddap/griddap/etopo180.csv?"+RELIEF_QUERY),
    "Every 120th native one-arc-minute node (2° sample spacing). Not 2° averages or full-resolution ETOPO2022. Elevations in metres relative to sea level. Negative indicates below sea level, not necessarily ocean."),
}
PLATE_LICENSE="https://opendatacommons.org/licenses/by/1.0/"

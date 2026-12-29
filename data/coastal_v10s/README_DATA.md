# COASTAL-V1.0S provider data and geography

All data are dated provider snapshots, not generated weather. Scientific JSON
packets have SHA-256 integrity protection; raw source URLs and checksums are
inside the packets. If fetching fails, prior data remain. Provider clocks differ.

| Dataset | Bundled reference / validity | Method |
|---|---|---|
| NOAA GFS | 2026-12-24 00 UTC; f000/f024/f048, 24–26 Dec 00 UTC | Native 0.25° indexed GRIB2 crop; U/V 10 m, 2 m temperature, pressure, precipitation f024/f048 |
| NOAA GFSwave | Same initialization and leads | Native 0.25° significant wave height, first swell partition, primary mean wave period |
| NOAA OISST v2.1 | 2026-12-23 preliminary daily blended analysis | Native 0.25° SST/anomaly (1971–2000 climatology) |
| Open-Meteo SMOC | 2026-12-25 and 26, 00 and 12 UTC; initialization not supplied | 225 nominal 1° samples near coast, real provider coordinates, model current |
| NOAA IBTrACS NI v04r01 | 1980–2026-12-11, 15,763 points | Historical/provisional records; not active detection |

GFS/GFSwave grids crop 66.5–98°E, 5–25.5°N; 83 × 127 centers. OISST is
offset by 0.125°, 82 × 126. State-only option selects grid centers within
simplified polygon and study window, not full state coverage. Atmospheric
grids include land/ocean; marine masks come from provider. Temperature
GDAL GRIB output verified in °C; pressure converted Pa to hPa.
Rain f024/f048 total water equivalent in kg/m² (numerically mm) since
initialization. No f000 rainfall or hourly intensity. Significant wave
height is not maximum wave height. No station-level forecasts or
measurements. Sample means unweighted; rectangles overlap and can include
other jurisdictions or waters.

Sources:
- NOAA Open Data Dissemination https://registry.opendata.aws/noaa-gfs-bdp-pds/
- NOAA GFSwave https://www.nco.ncep.noaa.gov/pmb/products/wave/
- NOAA OISST v2.1 https://www.ncei.noaa.gov/products/optimum-interpolation-sst
  doi:10.25921/RE9P-PT57; Huang et al. 2021 doi:10.1175/JCLI-D-20-0166.1.
- Open-Meteo Marine API https://open-meteo.com/en/docs/marine-weather-api
  (CC BY 4.0); requested meteofrance_currents, Copernicus Marine/Mercator SMOC
  https://data.marine.copernicus.eu/product/GLOBAL_ANALYSISFORECAST_PHY_001_024/description.
  Direction toward, 0° north and 90° east; derived east/north components.
  Sea-cell selection within 0.5° per coordinate; actual model positions retained.
  Requested 1° mesh is sparse; no interpolation performed.
  Free endpoint non-commercial only https://open-meteo.com/en/terms;
  workflow defaults disabled. Opt in only for eligible use or obtain license.
- NOAA IBTrACS https://www.ncei.noaa.gov/products/international-best-track-archive
  Knapp et al. 2010 doi:10.1175/2009BAMS2755.1. SIDs inside overlapping
  windows are not landfall counts or risk probabilities.
- Administrative reference polygons: geoBoundaries gbOpen IND ADM1,
  IND-ADM1-93758946, DataMeet India community, 2011 reference. Metadata
  archive/admin1_metadata.json. https://www.geoboundaries.org/
  https://projects.datameet.org/maps/states/
  Creative Commons Attribution 2.5 India
  https://creativecommons.org/licenses/by/2.5/in/.
  Selected 13 coastal ADM1 units, additional 0.012° topology-preserving
  simplification, normalized names. Non-authoritative visualization only,
  not maritime boundaries. Island polygons may contain no native grid centers.
- Natural Earth 50m coastlines and land polygons, public domain
  https://www.naturalearthdata.com/.

Official advisories (links only): IMD https://mausam.imd.gov.in/;
RSMC https://rsmcnewdelhi.imd.gov.in/; INCOIS https://incois.gov.in/site/services/osf.jsp.
KMZ uses every other native row/column (nominal 0.5°), all sparse currents,
date-only SST stamp, model timestamps and 2022 onward historical track points.
No interpolated tracks or synthetic hazard warnings.

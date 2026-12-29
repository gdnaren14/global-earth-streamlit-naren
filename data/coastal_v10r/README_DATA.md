# COASTAL-V1.0R scientific data
All snapshots are SHA-256 integrity protected canonical JSON, with acquisition/processing timestamp and source URL plus raw content checksum. Data in archive/ are dated real provider snapshots, not synthetic field generators. latest/ is populated by successful validated updates. Data providers can revise products.

## NOAA model analyses and forecasts
GFS atmospheric and GFSwave products downloaded from NOAA Open Data Dissemination S3 indexed GRIB2 byte ranges, initialization 2026-12-24 00 UTC, f000, f024 and f048 (valid 24, 25, 26 Dec 00 UTC). Forecast fields are model predictions not weather observations. Scope native global 0.25°, regional sample every 0.5°, 20–120°E and 50°S–35°N. Only fields selected:
- UGRD and VGRD at 10 m above ground and 850 hPa, m/s; PRMSL converted Pa to hPa; APCP f024 and f048 total accumulated water-equivalent precipitation since initialization (kg/m² numerically mm liquid water). No f000 rain. Derived second day = f048 minus f024; negative differences below -0.12 mm masked; smaller negative rounding differences clipped to zero.
- Wave HTSGW combined significant wave height m, SWELL first swell partition m (not total swell), PERPW primary wave mean period s; invalid/land values masked. No individual maximum wave height assertion.
- S3 data provider: https://registry.opendata.aws/noaa-gfs-bdp-pds/
- NOAA NCEP GFSwave documentation: https://www.nco.ncep.noaa.gov/pmb/products/wave/
Checksums of individually range-retrieved messages, not whole multi-message file. Valid and reference times and GRIB units/level checked before promotion.
Regional rectangles: Indian Ocean 20–120E, 48S–32N; Arabian Sea 44–78E, 4–30N; Bay of Bengal 78–100E, 4–26N. These are geographic analysis WINDOWS, not official basin boundaries; include nearby terrestrial areas in atmospheric fields. Wave masks from provider. Latitude-weighted means are sample summaries, not basin integrals. Maps are coarse display samples, cannot resolve station-level conditions.

## Ocean currents (SMOC)
Open-Meteo Marine API requested meteofrance_currents (surface merged ocean current model including Eulerian velocity, wave and tidal contributions), data CC BY 4.0, 359 ocean sample points, requested nominal mesh 4° (land mask Natural Earth 50m public domain). Actual model sea-cell coordinates retained in snapshot and CSV and accepted only within 0.5° in each coordinate; arrows use nominal grid for display. Valid 2026-12-25/26 at 00 and 12 UTC; model initialization not supplied by API. No current observational validation or navigational use. Speed m/s, direction TOWARD propagation (0° north, 90° east), converted to signed eastward/northward components. User-facing particle trails are frozen-field visualization, not Lagrangian drift or tide forecasts. Missing neighboring cells stop particle motion; coarse-grid interpolation can span unresolved land/islands and must not be used for routing.
Attribution: Open-Meteo https://open-meteo.com/en/docs/marine-weather-api; Copernicus Marine Service Global Ocean Physics Analysis and Forecast (SMOC) https://data.marine.copernicus.eu/product/GLOBAL_ANALYSISFORECAST_PHY_001_024/description.
Free Open-Meteo API is for non-commercial use only, subject to terms/limits https://open-meteo.com/en/terms. Redistribution of API data follows CC BY 4.0. Commercial refresh requires appropriate endpoint/license. Default workflow skips Open-Meteo until repository variable OPEN_METEO_ENABLED=true is set for eligible use.

## Cyclones
NOAA NCEI IBTrACS v04r01 North Indian Ocean CSV, 1980 onward, 15,763 archived track rows, 476 SIDs across NI data, latest track record 2026-12-11 UTC. Only rows with valid time/coordinates; archived and provisional points distinguished. WMO/USA winds (kt) and pressures (hPa) remain separate because averaging conventions differ; archive ID counts are not definitive frequency statistics. Does NOT supply an active cyclone detection/forecast alert. https://www.ncei.noaa.gov/products/international-best-track-archive
Knapp et al. 2010 doi:10.1175/2009BAMS2755.1. Latest official cyclonic-disturbance advisories: https://rsmcnewdelhi.imd.gov.in/.
## Monsoon climatology
NOAA PSL NCEP/NCAR Reanalysis 1 pressure level uwnd and vwnd monthly long-term 1991–2020 means; 850 hPa native 2.5° regional crop, arithmetic mean of monthly component means for JJAS (SW) and OND (NE). Not an official onset declaration or a current forecast; pressure surfaces can lie below high terrain. https://psl.noaa.gov/data/gridded/data.ncep.reanalysis.derived.html
Kalnay et al. (1996) doi:10.1175/1520-0477(1996)077<0437:TNYRP>2.0.CO;2.
Coastlines and land polygons from Natural Earth public domain; regional visualization not legal boundaries.

# COASTAL-V1.0A — Global Coastal Weather and Hydrology Observatory
Extends TECTONIC-V1.0C without replacing earlier pages. New page IDs 370–387, grouped in **Coastline & Coastal Monitoring**. No paid Google Earth or Cesium token. Shared pan/zoom geographic Canvas map (no WebGL, no map tiles). Coordinates are WGS84 and preset locations approximate city/offshore references, not gauges or official station coordinates.

## Installation into global-earth-streamlit-naren
1. Extract Upgrade Patch at repository root; merge pages/, live_engine/, data/, scripts/, google_earth/, tests/, docs/. Do not upload a nested release directory or ZIP as a page. Replace root app.py; do not delete existing pages.
2. Merge requirements into existing root requirements.txt: streamlit>=1.37, numpy, pandas (matplotlib>=3.7 only if rebuilding the PNG; all already present in TECTONIC-V1.0C). Root app uses st.navigation. On latest Streamlit, coastal maps use st.iframe; on older supported versions use st.components.v1.html.
3. Commit main, reboot Streamlit Cloud and open Coastline & Coastal Monitoring > Integrated Coastal Observatory (384).
4. For standalone local Streamlit, run `python -m pip install -r requirements.txt` then `streamlit run app.py` from repository root (Python 3.11/3.12 recommended for inherited scientific libraries).
5. Cumulative package includes the 183 previously released seismic scripts, 18 new coastal scripts, and the 2 earlier LIVE-V1.9B cyclone/landfall scripts with their source and demo/optional-import assets. It is not a complete copy of every earlier unrelated Earth Twin application; merge existing repository, do not delete it. The old scheduled cyclone workflows are not newly installed by this package.

## Actual GIS datasets
| File under data/coastal_v10a/ | Natural Earth source | Contents |
|---|---|---|
| coastlines.geojson | ne_110m_coastline | 134 lines, 4,994 segments; reused prior verified archive |
| coastlines_50m.geojson | ne_50m_coastline | 1,428 features, 1,429 lines, 58,987 segments |
| rivers_50m.geojson | ne_50m_rivers_lake_centerlines | 462 features, 895 component lines |
| land_50m.geojson | ne_50m_land | 1,420 polygon/multipolygon features |
The additional three files were retrieved from the official Natural Earth project GitHub raw GeoJSON files and inspected. All four are supplied with SHA256SUMS and source attribution. Natural Earth is public domain. Generalized coastline is not a high-resolution surveyed shoreline; the mapped shoreline may include inland seas. River centerlines are not gauge stations, river basins, drainage routing or flood extent. Land polygons are available to download and for optional import into existing pages 155/156 (state polygons separately required by the older India classification code). These polygons do not establish official landfall coordinates.

Data URLs:
- https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-coastline/
- https://www.naturalearthdata.com/downloads/50m-physical-vectors/
- https://www.naturalearthdata.com/about/terms-of-use/
The atlas can select 110m/50m, show major waterways and download each geometry file. Each forecast/data map includes the coastline; river analysis uses 50m and river/lake centerlines.

## New pages and data
| ID | Page | Analysis |
|---|---|---|
| 370 | Coastline Atlas | World, Indian Ocean, India and Karnataka coast; selectable vector detail; GIS/KMZ export |
| 371 | Coastal Distance Explorer | Unsigned shortest distance to selected generalized great-circle shoreline arcs |
| 372 | Coastal Rainfall Forecast | Hourly model precipitation, rain, showers, probability; preceding-hour time convention |
| 373 | Coastal Precipitation Accumulation | Running precipitation totals, complete UTC calendar-day totals; missing/gapped data interrupts accumulation |
| 374 | Coastal Weather Dashboard | Temperature, humidity, precipitation, wind and MSL pressure |
| 375 | Coastal Wind Pressure | Wind speed, gusts, direction, pressure; wind direction FROM north-clockwise convention |
| 376 | Coastal Cloud Temperature Humidity | Model cloud cover, temperature, relative humidity |
| 377 | Coastal Waves and Swell | Wave/swell height, period, direction on offshore model point |
| 378 | Coastal Sea Surface Temperature and Currents | SST, current velocity and direction toward which current flows |
| 379 | Coastal River Discharge | GloFAS modeled daily flow; actual grid location and river context |
| 380 | Coastal Rainfall River Discharge Comparison | Complete UTC day precipitation and model grid discharge matched by day; descriptive, not rainfall-runoff simulation |
| 381 | Coastal Reported Cyclones and Floods | GDACS GeoRSS TC/FL point reports, provider alert labels; not cyclone track |
| 382 | Coastal Historical Cyclone Tracks | Operator-supplied NOAA IBTrACS CSV subset, separate USA/WMO knots and source agency, timestamped playback in KML |
| 383 | Coastal Cyclone Track Proximity | Sampled track point distance to selected generalized shoreline (not landfall prediction) |
| 384 | Integrated Coastal Observatory | Independent weather, marine, river and GDACS statuses; optional 15-minute auto-refresh while active |
| 385 | Coastal Soil Moisture Evapotranspiration | Model shallow soil moisture, reference ET0 |
| 386 | Global Coastal Weather Sample Map | Up to 20 selected global reference points, shared valid time and color scale; no interpolated fields |
| 387 | Coastal Historical Rainfall Monsoon | Requested ERA5 daily precipitation, monthly totals only for complete calendar months; model reanalysis, not rain gauge data |

## Provider links and live behavior
- Weather: https://open-meteo.com/en/docs — forecast model output. UTC valid times; 1–7 forecast days, 0–7 previous model days; not station observations.
- Marine: https://open-meteo.com/en/docs/marine-weather-api — offshore model grid preference. Never use for navigation.
- River: https://open-meteo.com/en/docs/flood-api — GloFAS simulated/forecast river discharge, grid coordinates returned by provider. Around 5 km model grid; validate representative river, no flood depths.
- Archive: https://open-meteo.com/en/docs/historical-weather-api — ERA5 requested; limit one calendar-year-size query (up to 366 days), end at least seven days before current UTC date.
- GDACS: https://www.gdacs.org/feed_reference.aspx — reported TC/FL geolocated RSS entries. No forecast path, no event if missing point, an empty feed does not mean no hazard.
- NOAA IBTrACS: https://www.ncei.noaa.gov/products/international-best-track-archive — operator uploads CSV subset ≤15 MB, ≤75,000 source rows, ≤500 selected storm samples. Required SID, NAME, ISO_TIME, LAT, LON; optional USA_WIND, WMO_WIND, WMO_AGENCY, NATURE. Header-only template included, not a historical dataset.
- Official Indian cyclone and weather guidance: https://rsmcnewdelhi.imd.gov.in/ and https://mausam.imd.gov.in/ .
- Official Indian flood information: https://ffs.india-water.gov.in/ (CWC).
Open-Meteo endpoints are configured for public **non-commercial** access; verify provider license/rate limits and obtain suitable service plan for commercial or heavy multi-user deployment. No keys are stored in repository. JSON contains the provider retrieval time, requested and returned model grid coordinates, timestamps, units and source; retrieval time is not model initialization. Cached public requests expire after 15 minutes. Fetch button may reuse that cache. Integrated page only auto-refreshes during an active session if enabled. Null values remain missing; failed requests show explicit status, no synthetic fallback. These research displays do not replace official advisories or measured local data.

## Google Earth Pro
- Open `google_earth/coastal_v10a/coastline_atlas.kmz` for 110m world coastline.
- Open `google_earth/coastal_v10a/coastline_rivers_50m.kmz` for detailed generalized shoreline and major waterways.
- Each Streamlit forecast page exports timestamped model sample placemarks as KMZ. Historical cyclone tracks export date-time points plus track lines (not a forecast). For a time animation, use Google Earth's time slider. Nulls omitted; provider and units in placemark descriptions.
- Standalone Google Earth source ZIP contains local Python SPA/server and data; run:
  ```bash
  python -m pip install numpy
  python scripts/serve_coastal_v10a.py
  ```
  Open http://127.0.0.1:8768/ in your browser. Click fetch for weather, rainfall, wave height, river discharge or GDACS cyclone points. The local atlas includes 50m coastline and waterways, but the selected forecast points are not gridded weather maps. KML link updates after successful fetch. Open `live_coastal_network.kml` in Google Earth while server runs; default Mangaluru weather points, 15 minute refresh. Change query coordinates/kind via SPA or edit network link (forecast kinds weather/rain/marine/river/cyclones). Port can be configured, but the bundled network link points to 8768. Server is loopback only; no deployment or exposure to public network.

## Testing
`python -m unittest discover -s tests -p 'test_coastal_v10a.py' -v`
`python tests/smoke_coastal_spa.py` tests HTTP using synthetic fixtures.
`python tests/smoke_streamlit_coastal.py` exercises all new pages and fetch buttons with synthetic fixtures. Browser test option `--browser` requires a working installed Chromium/Playwright and was blocked in build host. See the separate verification report for actual live provider checks, package and registration tests.

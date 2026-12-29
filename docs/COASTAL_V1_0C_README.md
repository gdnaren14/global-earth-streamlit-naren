# COASTAL-V1.0C — River Basin, Reservoir, Dam and Flood Forecasting Digital Twin

Release: 23 December 2026. Extends COASTAL-V1.0B. For research/education only; do not use for safety decisions, dam operations, navigation or flood warnings.

## Install or upgrade
Recommended for global-earth-streamlit-naren: download and extract the upgrade ZIP, copy its **contents** into the same existing repository paths. Do not create an extra wrapper folder or upload ZIP files as source. Keep all previous pages, data and engines. Back up app.py; replace it with the new automatic-navigation file. If the download renames it, use app.py in the repository root. Merge dependency lines rather than remove packages needed by your own repository. Python 3.12 recommended.
- app.py, requirements.txt -> root (merge requirements).
- pages/401_*.py through 412_*.py -> pages/.
- live_engine/coastal_v10c/ -> same directory.
- data/coastal_v10c/ -> same directory; keep archive/ and latest/.
- google_earth/coastal_v10c/ -> same directory.
- scripts/, tests/, docs/ -> matching root directories.
- .github/workflows/coastal_v10c_refresh.yml -> .github/workflows/.

The patch depends on earlier coastal_v10a and coastal_v10b sources/assets. If they are absent, use cumulative ZIP or merge previous package first. The cumulative source is the released V1.0B baseline + this patch; not a clone of every file in the user's repository. On Windows:
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Streamlit Cloud: set app.py as main file and redeploy/reboot if sidebar is stale. Select **Coastline & Coastal Monitoring** (43 installed coastal page scripts in cumulative package, 370–412). Total cumulative scientific page scripts: 228. Empty/invalid scripts are skipped and routes made unique; presence checks do not test runtime of unrelated pages.

## Module inventory
| CH | Page | Source and method |
|---|---|---|
| CH001 | 401 Global River Discharge Monitoring | GloFAS via Open-Meteo sampled modeled discharge; requested and actual grid positions |
| CH002 | 402 Indian River Basin Digital Twin | HydroBASINS Asia level 3/6 download and point-in-polygon lookup; authorized upload |
| CH003 | 403 Karnataka River Systems | Natural Earth 1:10m global river/lake centerline geometry, Karnataka regional selection |
| CH004 | 404 Dam and Reservoir GIS Atlas | 230 generalized Natural Earth reservoirs, 115 dam-name attributes, explicit dam-point CSV import |
| CH005 | 405 Reservoir Water Level Monitoring | Published USBR monthly table, RISE item 508 adapter, authorized India reservoir level and capacity CSV |
| CH006 | 406 GloFAS Flood Forecasting | Daily model central discharge, mean/median/p25/p75 via Open-Meteo; not direct EWDS issue-time forecasts |
| CH007 | 407 NASA IMERG Numerical Rainfall Grids | Authorized HDF5 or NetCDF4 (HDF5-backed) file, explicit axes, stride, fill/scale/offset, product/date/units, CSV/KMZ |
| CH008 | 408 Rainfall Runoff Simulation | Daily mass-balanced soil bucket and linear routing store; uncalibrated reference scenario |
| CH009 | 409 Satellite Flood Extent Analysis | Actual dated VIIRS imagery from V1.0B, before/after WGS84 polygon union/intersection/difference and approximate spherical area |
| CH010 | 410 Western Ghats Watershed Monitoring | Basin feature lookup, historical ERA5 point rain samples; not complete basin averages |
| CH011 | 411 Coastal Storm Surge Model Integration | External tide + surge CSV with datum/source, UTC time alignment; separate combined sea-level model |
| CH012 | 412 Integrated Coastal Disaster Monitoring | Timestamped source inventory, map, source links, downloads, no combined hazard score |

## Dynamic provider access
Open-Meteo GloFAS model: https://open-meteo.com/en/docs/flood-api . Choose geographic lookup points, days and Fetch provider data. The nearest grid may be the wrong river reach (including low/zero values); no gauge correspondence is asserted. Ensemble quantiles are not probabilities of flooding. For direct operational GloFAS use https://www.globalfloods.eu/ and EWDS data terms https://ewds.climate.copernicus.eu/datasets/cems-glofas-forecast . The snapshot has provider valid day labels, retrieval UTC timestamp and returned coordinates; model issue time is not supplied.
HydroBASINS (https://www.hydrosheds.org/products/hydrobasins) source terms must be reviewed before fetch/redistribution. Level 3 Asia download parsed successfully; level 6 was unavailable (403). Upload a permitted GeoJSON as alternate. The supplied approximate geographic references are not official river or gauge locations. 
Reservoir polygons are not dam coordinates. Global Dam Watch CC BY 4.0 source: https://doi.org/10.6084/m9.figshare.25988293.v1 ; direct dataset metadata request returned 403. Normalize authorized point table to name,lat,lon,source. Indian reservoir data: use the CWC bulletin/India-WRIS authorized observations, normalize source time in UTC and specify vertical datum. RISE HTTP 503 was observed; the bundled published 2025 Lake Powell monthly data from USBR table are real historic date/value pairs, **not current readings**, and the table does not specify vertical datum. RISE adapter tested with fixture only.
NASA IMERG procedure: sign in to https://search.earthdata.nasa.gov/, choose authorized daily or half-hourly IMERG product/version, subset region/date, download the HDF5-backed numeric NetCDF4 or HDF5 file (max 100 MB). Inspect inventory, select lat/lon/precipitation paths and actual axis order, time index, extent/stride; provide source and valid time. File units preserved; if absent specify verified units. No automatic rate-to-accumulation conversion, no georeferencing of image colors. A real NASA numeric file was not retrieved; parser tested with synthetic packed arrays. 
For surge, select compatible tide and model surge anomaly product (e.g. https://cds.climate.copernicus.eu/datasets/sis-water-level-change-timeseries-cmip6?tab=overview is GTSM reanalysis/climate projection, not operational storm warning). Normalize to template; confirm same location, UTC time, datum/reference, units. Tide + surge is arithmetic still-water context, not coupled hydrodynamics, wave setup, runup, inundation or evacuation guidance.
Rainfall-runoff equation: rain fills soil to capacity, excess enters routing store; evaporation removes up to available soil; daily release = (1-exp(-1/tau))*routing water depth; discharge (m³/s) = daily release mm × area km² × 1000 / 86400. Initial soil/routing, rainfall, evaporation, storage change and outflow are conserved. No calibration or physical flood skill claimed.
Satellite extent: use same classification, coverage, date labels, CRS84/WGS84; polygon area is spherical approximation. No inference that omitted/cloud pixels are dry.

## Automatic snapshot refresh
Upload .github/workflows/coastal_v10c_refresh.yml; GitHub Actions -> **Refresh COASTAL V1.0C hydrology snapshots** -> Run workflow. Every six hours best-effort. Repository write permissions/branch policy must allow push; local alternative:
```powershell
python scripts/update_coastal_v10c.py
```
Refreshes eight discharge lookup sites, one ensemble lookup, and offshore combined marine water-level samples only. Preserves previous files on provider failure. SHA-256 manifest checks snapshot integrity. Western Ghats historical rainfall and reservoir observations are separate archive/manual fetch; NASA imagery schedule from V1.0B remains. No continuous operational monitoring or guaranteed latency.

## Google Earth Pro
Extract the independent Google Earth package to a local folder. Open prebuilt files under google_earth/coastal_v10c/ using File -> Open. Ten KMZs include global/regional waterways, reservoir atlas, historical Lake Powell monthly levels, modeled discharge/ensemble/rainfall/combined water level, rendered VIIRS archive, synthetic reference runoff. NetworkLink refreshes model forecast samples through localhost.
```powershell
python -m pip install -r requirements-coastal-v10c.txt
python scripts/coastal_v10c_gateway.py --port 8770
```
Keep the terminal running; open google_earth/coastal_v10c/live_river_discharge_network.kml. Refresh interval 15 minutes, loopback only. If provider unavailable it returns error rather than fabricated data.
Standalone exports:
```powershell
python scripts/export_coastal_v10c.py discharge river.kmz --site "Netravati near Mangaluru"
python scripts/export_coastal_v10c.py basin basin.kmz --site "Cauvery near Srirangapatna" --confirmed-provider-terms
python scripts/export_coastal_v10c.py reservoir levels.kmz --input authorized_levels.csv
python scripts/export_coastal_v10c.py imerg-hdf5 rainfall.kmz --input file.nc4 --source "Product version and UTC valid time" --order time,lon,lat --stride 3
python scripts/export_coastal_v10c.py flood flood.kmz --input extents.geojson --source "Provider, date, classification"
```
Adjust data paths and axis order to file inventory; read terms first. Other options via --help. KML includes data type and source metadata; time stamps use provider date/time labels. No actual dam markers inferred from reservoir polygons. Source import/export and local gateway verified, not Google Earth Pro native GUI.

# COASTAL-V1.0B – Advanced Coastal Hydrology and Cyclone Digital Twin
Release: 23 December 2026. Research and educational visualization; no emergency guidance, navigation, prediction or operational flood evacuation decisions.

## Install / upgrade your existing GitHub repository
Recommended: extract the upgrade ZIP, then copy **contents**, retaining paths. Do not upload the ZIP or create an extra wrapper folder. Use the root of global-earth-streamlit-naren. Keep existing page and engine scripts. Back up your current app.py; use this automatic-navigation replacement if you want the newest page group. The cumulative ZIP is a standalone cumulative baseline of V1.0A + the earlier packages included there, not a complete copy of your live GitHub repository. Prefer the patch if your repository has additional code.
- app.py → root
- requirements.txt → root; merge dependencies if your existing file includes other packages.
- pages/388_*.py through 400_*.py → pages/
- live_engine/coastal_v10b/ → live_engine/coastal_v10b/
- data/coastal_v10b/ → data/coastal_v10b/
- google_earth/coastal_v10b/ → google_earth/coastal_v10b/
- scripts/ → scripts/
- .github/workflows/coastal_v10b_refresh.yml → .github/workflows/
- tests/ → tests/
- docs/ → docs/

This patch needs V1.0A (Natural Earth layers, coastal_v10a utilities), the prior landfall_v19a engine and V1.0L terrain assets. If not installed, use the cumulative package or first merge those dependencies. The Google Earth ZIP includes its own required baseline code/data.
Use Python 3.12, install requirements:
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
On Streamlit Cloud use app.py as main file path, Python 3.12 when possible. Merge requirements rather than remove your existing dependencies. After committing, reboot the app if the sidebar is unchanged. Search for **Coastline & Coastal Monitoring**; 370–400 = 31 coastal pages. The app dynamically discovers all present valid Python page files, skips empty/syntax-invalid scripts and registers unique routes. A syntax check does not validate every preexisting page or missing module.

## Page inventory
388 Global River Network Atlas; 389 Global River Basin Atlas; 390 Basin Rainfall Analysis; 391 NASA GPM IMERG Rainfall; 392 Coastal Elevation and Bathymetry; 393 Ocean Sea Surface Temperature; 394 Coastal Water Level and Storm Surge; 395 Historical Cyclone Landfall Statistics; 396 Indian Coastal Districts; 397 Monsoon Rainfall Animation; 398 Flood Inundation and Satellite Observations; 399 Global Coastal Weather Animation; 400 Advanced Coastal Data Status and Google Earth.

## Data and dynamic updates
Archived source files are in data/coastal_v10b; provenance.json, ATTRIBUTION.md and the provider district metadata explain sources and licenses. All three archived NASA WMS layers are supplied for 2025-08-15 in the northern Indian Ocean/India extent. NASA source legends are included. Select **Fetch selected date from NASA GIBS** for a new date/region. WMS rendering is imagery, not numeric HDF5 or NetCDF; transparent areas are unavailable or not rendered, not automatically zero. NOAA OISST numeric endpoint returned 503 during tests; retry or import authorized numerical SST data. 
For HydroBASINS select a region, review the terms checkbox and fetch; the application supports all nine provider region files at level 3. No HydroBASINS source archives redistributed. Basin rainfall inputs require real regular latitude/longitude grid centers, explicit missing values, polygon, units and period; no HDF5-to-grid conversion is claimed. 
ERA5 historical sampled monsoon timeline and numerical model forecast timeline use twenty independent requested points; returned provider coordinates retained. Play/Pause and timestamp slider are on Plotly animation. Use source data for higher-resolution grids. Water level is combined model height relative to MSL, not a pure surge measurement. Surge-only import requires time_utc,lat,lon,surge_m,source,vertical_reference. Flood polygon import must describe date and whether observation or simulation. No hydrodynamic solver, damage model, automatic landfall declaration or evacuation thresholds are supplied.
Historical cyclone archive: 116 parsed North Indian Ocean tracks from 2015–2024 (including non-spur systems of varying nature); estimated transitions are not official landfalls. Track gaps >12 h are skipped; 10 km sampling may miss small islands. Indian ADM2 geometry represents 2021; proximity screen 0.10 degrees angular tolerance approximates potential coast-near districts, not an official classification.

### Optional scheduled refresh
Commit .github/workflows/coastal_v10b_refresh.yml to default branch. Open GitHub Actions → Refresh coastal NASA imagery → Run workflow. Repository workflow write permissions and branch rules must permit the commit/push; if not, use local refresh or approved PR workflow. No credentials required for the public NASA WMS. Scheduled every six hours UTC, with a 2-day lag. GitHub scheduling is best effort. Only changes in data/coastal_v10b/latest/ are committed, with SHA256 and source dates. Previous successful snapshots are retained on errors. This does not schedule all external providers. In Streamlit pages 391/393/398 select **Latest scheduled snapshot**. Other live pages use Fetch / refresh; 15-minute forecast cache and 24-hour archive cache. 
Local refresh: python scripts/update_coastal_v10b.py

## Google Earth Pro (Windows)
Extract the Google Earth Pro ZIP separately to a local directory, e.g. C:\\EarthTwin\\COASTAL_V1_0B. Open KMZs under google_earth/coastal_v10b from File → Open. Don't unzip a KMZ. Archive layers are fixed dates; enable Places and time slider as needed. The network KML opens a local gateway:
```powershell
cd C:\EarthTwin\COASTAL_V1_0B
python -m pip install -r requirements-coastal-v10b.txt
python scripts/coastal_v10b_gateway.py --port 8769
```
Keep terminal running; open google_earth/coastal_v10b/live_coastal_imagery_network.kml. Each link updates every 15 minutes; default date UTC minus two days; provider outages can prevent refresh. No Streamlit Cloud URL is needed; this server is loopback only and is not public.
Additional source exports:
```powershell
python scripts/export_coastal_v10b.py districts districts.kmz
python scripts/export_coastal_v10b.py cyclones historical_crossings.kmz
python scripts/export_coastal_v10b.py basins india_basins.kmz --region Asia --confirmed-provider-terms
python scripts/export_coastal_v10b.py forecast precipitation_samples.kmz
python scripts/export_coastal_v10b.py water coastal_water.kmz --lat 12.91 --lon 74.4
```
Use --confirmed-provider-terms only after reviewing the HydroBASINS license. For licensed source GeoJSON/CSV see --help. Offline prebuilt exports include river/coast atlas, regional terrain, historical cyclone crossing estimates, India coast-near district candidates and NASA archive overlays.

## Verification
Run python -m unittest discover -s tests -p "test_coastal_v10b.py". Run Streamlit entry smoke and interaction tests separately. Read COASTAL_V1_0B_Verification.txt for observed results, including unavailable endpoints. Tests are not scientific field validation or proof of Cloud/GE Pro rendering.

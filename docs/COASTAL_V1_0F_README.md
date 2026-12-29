# COASTAL-V1.0F — Ocean–Atmosphere Coupling and Climate Teleconnections Digital Twin
Release extension of V1.0E. 12 new Streamlit pages CH037–CH048, IDs 437–448. Works with CPU-based Matplotlib maps; no Cesium or WebGL dependency for these pages.

## New modules
| ID | Page | Method |
|---|---|---|
| CH037 | 437_ENSO_Climate_Index.py | NOAA CPC monthly Niño 3.4 ERSSTv5 anomaly |
| CH038 | 438_Indian_Ocean_Dipole.py | NOAA PSL HadISST DMI |
| CH039 | 439_Madden_Julian_Oscillation.py | BOM daily RMM1/RMM2, provider phase, amplitude |
| CH040 | 440_Arabian_Sea_SST.py | NOAA OISST regional daily sample; optional marine model points |
| CH041 | 441_Bay_of_Bengal_SST.py | same in eastern region |
| CH042 | 442_Ocean_Heat_Content.py | authorized profile CSV, numerical integration |
| CH043 | 443_Ocean_Evaporation.py | estimated bulk evaporation/condensation |
| CH044 | 444_Ocean_Surface_Wind.py | model wind at matched offshore model samples |
| CH045 | 445_SST_Rainfall_Correlation.py | month-aligned offshore SST/coastal ERA5 precipitation |
| CH046 | 446_Seasonal_Ocean_Atmosphere_Climatology.py | sample-period calendar-month means |
| CH047 | 447_Cyclone_Environmental_Conditions.py | FENGAL IBTrACS track and nearby ocean SST |
| CH048 | 448_Climate_Teleconnections_Dashboard.py | combined data status, provenance, manual provider refresh |

## Upload to GitHub
Use Upgrade_Patch if prior releases already installed; otherwise use Cumulative_Streamlit. Extract ZIP (do not upload ZIP as app code). Copy the contents into your existing repo root, preserving names and paths. The cumulative version contains 264 scientific page scripts, including 79 coastal pages (IDs 370–448). Merge root requirements.txt and app.py with your own unique additions if any; the supplied app.py comes from tested V1.0E cumulative baseline, not a live read of your repository. Never store secrets in source.
URL: https://github.com/gdnaren14/global-earth-streamlit-naren
Upload path list:
- app.py and requirements.txt: repository root
- pages/437_*.py through pages/448_*.py: repository pages/
- live_engine/coastal_v10f/: repository live_engine/coastal_v10f/
- data/coastal_v10f/: repository data/coastal_v10f/ (include archive/ AND manifest.json)
- google_earth/coastal_v10f/: repository google_earth/coastal_v10f/
- scripts/: repository scripts/
- tests/test_coastal_v10f.py: repository tests/
- .github/workflows/coastal_v10f_refresh.yml: root .github/workflows/ (dot folder; may be hidden in Explorer)
- docs/: repository docs/
If uploading through GitHub's web interface and workflow folder does not exist, select Code → Add file → Create new file and enter .github/workflows/coastal_v10f_refresh.yml as the entire filename. Paste YAML, commit. Do not place workflows inside pages/ or data/. If app's requirements contain your additional libraries, merge rather than discard them. Recommended local Python 3.11/3.12; tests ran on Python 3.12.
Local run (Windows PowerShell or command prompt from repo root):
    py -3.11 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m streamlit run app.py
Community Cloud: https://share.streamlit.io/ → existing app / New app → repository, main branch, app.py. Set supported Python version (3.11/3.12 if available). On existing app reboot after a commit if required. Open Home → Coastline & Coastal Monitoring → Climate Teleconnections Dashboard.

## Dynamic sources and refresh
Public-data adapter calls made in this release, no API secrets required for these research endpoints. Providers impose access conditions/rate limits; check their terms before large-scale or commercial use.
https://www.cpc.ncep.noaa.gov/data/indices/
https://psl.noaa.gov/data/timeseries/month/DMI/
https://www.bom.gov.au/climate/mjo/
https://www.ncei.noaa.gov/products/optimum-interpolation-sst
https://www.ncei.noaa.gov/products/extended-reconstructed-sst
https://open-meteo.com/en/docs
https://open-meteo.com/en/docs/marine-weather-api
https://open-meteo.com/en/docs/historical-weather-api
https://www.ncei.noaa.gov/products/international-best-track-archive
https://argo.ucsd.edu/data/
- NOAA daily OISST downloaded from NCEI full native netCDF then selected 1° centers within broad regional rectangles; not official basin polygons. The preferred old ERDDAP endpoint returned 503; direct NCEI file download worked. The refresh requests a date 45 days in the past to favor finalized archival data.
- Niño3.4 and DMI are monthly published indices, not current-day climate observations or operational ENSO/IOD classification.
- RMM data downloaded 2026-12-24, last supplied valid data 2024-02-24; stale warning is deliberate. The upstream file changes methodology from 2014. Refresh cannot make a stale source current.
- GFS requested forecast and marine model SST provider grids: 20 sites, 72 hourly samples per site, independently returned coordinates; merge exact UTC valid hours and reject >75 km separation or sea selection offset. Source issuance time not established. Do not interpret as station measurements. Forecast time selection includes future hours, not all hours are current.
- ERA5 reanalysis precipitation_sum (total precipitation) and ERSSTv5 absolute monthly SST, January 2023–December 2025. Offshore sites 12N 72E and 12N 84E paired with Mangaluru and Chennai grid points. The monthly aggregation requires all complete days; correlations do not establish causality.
- Heat content: upload a profile CSV with header profile_id,time_utc,lat,lon,depth_m,temperature_C,source. Temperature in Celsius, depth positive down in meters, UTC, profile covers 0 to bottom and spacing <=50 m. Constant density and heat capacity, layer heat relative to selected temperature (J/m²); no extrapolation. Synthetic example is clearly labeled, never interpreted as observation; live Argo acquisition is not connected. Download measured/authorized profile data from provider, normalize and upload. 
- Neutral bulk evaporation approximation: q from SST/air vapor pressure and surface pressure, rho from virtual temperature, constant transfer coefficient 0.0012, convert kg/m²/s to mm/day equivalent. This is not true provider latent heat flux; negative values correspond to condensation. No stability or wave feedback.
- FENGAL retrospective native OISST matching within 75 km, same UTC day and track within 6h of daily midpoint. 4 valid matches across 5 selected days and 87 IBTrACS main-track fixes; Dec 2 lacked a nearby valid ocean grid and is omitted. No cyclone forecast.
- All map data preserves actual sampled coordinates; Natural Earth generalized coastlines are public domain.
- Numeric source license and attribution: NOAA NCEI, NOAA CPC, NOAA PSL, BOM, Open-Meteo and its underlying providers named in each JSON; see provider terms and attribution for redistribution. Open-Meteo weather data: attribution to Open-Meteo and upstream ECMWF/NOAA models; see https://open-meteo.com/en/terms. Bundles contain normalized numeric samples, not original provider images.

Run local refresh:
    python -m scripts.update_coastal_v10f
    python -m scripts.build_coastal_v10f_exports
Optional one-time historical rebuild (39+5 public source file requests; leave unchanged if a source is missing):
    python -m scripts.rebuild_coastal_v10f_history --dataset all
Preview regeneration:
    python -m scripts.build_coastal_v10f_preview
When one provider fails, preserve its prior snapshot and report status. Updates stored in data/coastal_v10f/latest/ with SHA-256 manifest; latest overrides archive. No invented data. Streamlit manual refresh writes local instance cache; cloud filesystem can be ephemeral. Persist with GitHub Actions:
1. Commit .github/workflows/coastal_v10f_refresh.yml to main.
2. Go to https://github.com/gdnaren14/global-earth-streamlit-naren/actions.
3. Select "Refresh coastal climate and ocean data", Run workflow → main → Run workflow. If disabled, enable Actions; ensure workflow contents write permission and branch rules permit bot commits.
4. Inspect logs, data/coastal_v10f/latest/refresh_status.json and KMZ updates. Schedule 01:21, 07:21, 13:21, 19:21 UTC, not exact real-time. GitHub schedules can be delayed.
5. On Streamlit reload/allow 10 minutes for cache expiry. No paid token explicitly needed for these endpoints; check provider terms and quotas.

## Google Earth Pro
Independent Google_Earth_Pro ZIP contains data, Python engine, export/refresh scripts, requirements and KMZs. Extract and open google_earth/coastal_v10f/ocean_atmosphere_atlas.kml in desktop Google Earth Pro. Keep sibling KMZs together. The included eight KMZs are provider-time snapshots; colors are relative to min/max of each layer, not a common cross-layer legend. Wind arrow length is a display scale only, not a trajectory or forward motion. Index placemarks are symbolic regional labels, not station measurements.
If GitHub raw files are public, after publishing workflow updates, open ocean_atmosphere_live_network.kml instead: it links the eight KMZs on main with a 21600-second refresh interval. It will not work for a private repo, unavailable GitHub service, or files not yet uploaded. No credentials should be embedded. Local offline atlas works without public GitHub access. To rebuild with fresh data, run the two scripts above in extracted source directory (install requirements-coastal-v10f.txt).
No native Google Earth GUI or actual Streamlit Cloud deployment performed. Validation is local software and structural XML tests.

## Verification commands
    python -m unittest discover -s tests -p "test_coastal_v10f.py"
    python -m unittest discover -s tests -p "test_*.py"
No source module converts climate indices to an operational hazard probability. Models and calculations are for research and education; follow authorized national meteorological, coastal, and disaster warning agencies for decisions.

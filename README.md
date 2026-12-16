# LIVE-V1.0B — Global Earth Digital Twin scientific grid engine

This is an add-on for https://github.com/gdnaren14/global-earth-streamlit-naren/ as well as a standalone app. It is a research visualization, not an operational weather, marine or health-warning service. It is not a copy of another website.

## Release evidence

**40/40 tests passed** in the build's Python 3.12 Linux environment (38 engine tests, 2 Streamlit AppTest tests). Raw NOAA GRIB2 field messages were acquired over HTTPS from NOAA's public AWS bucket using exact byte ranges; ecCodes decoded real fields. The bundled sample is historical: **14 December 2026 00:00 UTC** (forecast lead 0 h). NOAA GFS wind and 2 m temperature and NOAA GFS-Wave significant wave height passed. CAMS actual PM data download needs your ADS account/API configuration and accepted license; not executed. Both GRIB2 and NetCDF PM decoding, unit conversion and globe overlays were exercised with explicitly synthetic test fixtures. Do not import the synthetic fixture as model data. Browser graphics, Google Earth Pro rendering, public Pages deployment, Windows and CAMS authenticated acquisition remain target-side acceptance steps. No modification was made to your GitHub repository.

| Output | Source | Native grid | Display grid | Units |
|---|---|---|---|---|
| wind | NOAA GFS UGRD/VGRD 10 m | 0.25°, 721 x 1440 nodes | 1°, 180 x 360 cells | m/s |
| temperature | NOAA GFS TMP 2 m | 0.25° | 1° | °C |
| wave | NOAA GFS-Wave HTSGW surface | 0.25° | 1° | m |
| PM2.5 | CAMS pm2p5, param 210073 | provider-dependent | configurable | µg/m³ |
| PM10 | CAMS pm10, param 210074 | provider-dependent | configurable | µg/m³ |

The model fields are forecasts/analyses, not direct measurements. PM colors are visualization ranges, not health thresholds or AQI. Wave height is significant wave height, not maximum waves.

## Files and architecture

- `live_b/noaa.py`: GFS and GFS-Wave AWS inventory/range downloader, exact HTTP range checks, byte budget, bounded cycle search.
- `live_b/cams.py`: CDSAPI adapter for the authorized CAMS ADS forecast request.
- `live_b/decode.py`: ecCodes GRIB and xarray NetCDF decoders, field/level/run/valid-time checks.
- `live_b/grid.py`: canonical cell-centered periodic global grid, explicit units and nearest-source cell resampling, missing-data masks, wind speed/direction, compressed NPZ.
- `live_b/store.py`: immutable checksummed snapshots, atomic manifest, single-writer contract.
- `live_b/remote.py`: trusted HTTPS static publisher client, validates paths/sha256 and bounded downloads.
- `live_b/render.py`: matching engineering palettes, geographic raster KMZ with two hemispheres, legend, optional sampled wind arrows, KML NetworkLink.
- `live_b/web.py`: Streamlit global layer selector, time/provenance, Plotly heatmap with coastline, optional Canvas 2D particles, KMZ download, refresh.
- `live_b/assets/`: natural earth coastline GeoJSON and original Canvas HTML.
- `live_b/cli.py`: acquisition, import, export, status, demo and NetworkLink.
- `live_b_app.py`: standalone app; `pages/35_Global_Scientific_Grids.py`: add-on for existing multipage app.
- `fixtures/cams_synthetic.grib2`: encoded constant-value regression GRIB; NEVER real data, use --kind synthetic.
- `examples/source_noaa/`: real raw selected GFS/GFS-Wave messages, not complete model files.
- `examples/provider_snapshot/`: real 1° NOAA snapshots/manifest; `examples/noaa_kmz/`: sample KMZ overlays and preview images.
- `examples/synthetic_kmz/`: separate synthetic examples; `examples/noaa_snapshot_statistics.json`: measured grid statistics and provenance.
- `tests/`, `verification.txt`: regression.
- `.github/workflows/`: CI, scheduled NOAA artifacts, opt-in Pages publishing example (not active until renamed/configured).

## Installation (Windows / WSL recommended for scientific acquisition)

Extract to a new directory; do not overwrite the existing app.py or old requirements. Python 3.12 in Linux was tested. Windows native ecCodes support varies, so use WSL2 Ubuntu, Linux, or a conda-forge environment with ecCodes if pip fails.

PowerShell (native, where compatible):
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m eccodes selfcheck
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m streamlit run live_b_app.py
```
Viewer-only on native Windows: install requirements-viewer.txt instead for bundled snapshots or remote published data. This avoids local ecCodes GRIB acquisition. For acquisition use requirements.txt (or requirements-engine.txt for CLI-only).

WSL/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m eccodes selfcheck
python -m unittest discover -s tests -v
python -m streamlit run live_b_app.py
```
If the ecCodes selfcheck fails, see https://github.com/ecmwf/eccodes-python and install the compatible library (e.g. conda-forge eccodes/python-eccodes) in the environment. Standalone KMZ files open without Python. Engine-only acquisition/export needs requirements-engine.txt, not Streamlit.

## Step 1: see actual bundled NOAA maps

Start the app. Choose **Bundled NOAA historical sample**, then wind, temperature or wave. The included timestamp is not today's current weather. PM layers will show unavailable, intentionally. Choose Synthetic test fixtures to view all five test fields (including PM overlays), not real data. Choose Animate wind direction for browser Canvas 2D when wind is selected. No Cesium or WebGL is necessary. Colors clip at the documented legend min/max. Model grid nearest resampling does not add physical resolution; use a smaller display spacing only when the source supports it.

## Step 2: acquire new real NOAA grids

```bash
python -m live_b.cli fetch-noaa --cycle auto --lead 0 --resolution 1
python -m live_b.cli status
python -m live_b.cli export --out exports/noaa
```
Select Provider snapshots in Streamlit. Each run uses the available model cycles (UTC 00/06/12/18). Auto tries at most four candidate cycles, beginning with a five-hour availability allowance, not a guarantee of NOAA readiness. If a provider error occurs, the last valid manifest is unchanged. Explicit cycle example:
```bash
python -m live_b.cli fetch-noaa --cycle 2026121400 --lead 0 --resolution 1
```
The explicit historical run is the one fetched in the build. Retention may change; use bundled raw if unavailable. Lead 0–120 supported by CLI; not every product has every lead, so check inventory and use a supported forecast hour. Both weather and wave must validate before combined publication; use --product atmos or --product wave to acquire independently. Product valid times can differ if updated separately. Rendered layers show their own timestamps. Downloads use selected messages only, not full hundreds-of-megabytes GFS file. Never launch unbounded parallel downloads or commit raw acquisition folders.

To reproduce from bundled source without a network:
```bash
python -m live_b.cli import-grib examples/source_noaa/atmos.grib2 --product atmos --resolution 1
python -m live_b.cli import-grib examples/source_noaa/wave.grib2 --product wave --resolution 1
python -m live_b.cli export
```
When importing local files, the provider/product selection is your provenance assertion. Check it against the original download before using model mode. NOAA network fetch also records original URLs and requested run/valid times.

## Step 3: real CAMS PM2.5 and PM10

1. Register/login at https://ads.atmosphere.copernicus.eu/ and accept dataset license.
2. Go to https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts?tab=download
3. Select forecast, both variables particulate matter 2.5 µm and 10 µm, whole available region, one date, one initialization time, one forecast lead, and GRIB. Select single-level/surface fields, not pressure or model levels.
4. Configure the API client using https://ads.atmosphere.copernicus.eu/how-to-api (store credentials privately; never send them or commit them to GitHub). Use the provider's generated API request dictionary; save ONLY the dataset request object (not credentials) as cams_request.json. API fields can evolve. Do not blindly reuse a guessed request. This adapter validates variables, global region and one selection for each requested time field.
5. Execute:
```bash
python -m live_b.cli fetch-cams --request cams_request.json --raw work/raw/cams.grib --resolution 1
python -m live_b.cli export --layer pm25
python -m live_b.cli export --layer pm10
```
Alternatively download a single-run single-lead GRIB file manually, then:
```bash
python -m live_b.cli import-grib your_cams.grib --product cams --resolution 1
```
For preselected rectilinear NetCDF:
```bash
python -m live_b.cli import-netcdf your_selected.nc --product cams --variables '{"pm25":"pm2p5","pm10":"pm10"}' --run-time 2026-12-14T00:00:00Z --valid-time 2026-12-14T00:00:00Z
```
Use your actual input names and epochs. NetCDF import requires one selected 2D latitude/longitude slice per field and verified surface/height selection; dedicated valid_time/forecast_reference_time coordinates are checked when available. GRIB directly validates level, parameter and time. CAMS mass concentration kg/m³ converts to µg/m³ by multiplying by 10^9. Follow license and attribution terms, e.g. include CAMS/ECMWF and dataset DOI 10.24381/04a0b097. User-side authenticated download remains untested.

Synthetic fixture check (different store):
```bash
python -m live_b.cli import-grib fixtures/cams_synthetic.grib2 --product cams --kind synthetic --root data/cams_test --resolution 2
python -m live_b.cli export --root data/cams_test --out exports/cams_test
```

## Step 4: Google Earth Pro

Open File > Open, select any .kmz from examples/noaa_kmz or exports/noaa. In Places toggle visibility of layers; if two legends overlap, turn one layer off. Each uses east and west geographic raster assets, missing cells transparent, timestamp and labeled scale. Wind arrows are sampled direction glyphs of schematic length, not actual physical trajectories. Google Earth Pro rendering has not been visually tested in this environment. Use the separately labeled synthetic PM KMZ examples only to inspect rendering and UI, not real forecasts.

## Step 5: merge into your existing GitHub project

Add `live_b/`, `pages/35_Global_Scientific_Grids.py`, `examples/provider_snapshot/` and (optional) test, docs, workflow, fixture directories. Merge requirements.txt entries into your original requirements rather than replacing it. Keep root app.py and add-ons 01–34. If you use a custom st.navigation router that enumerates numbered files, it discovers 35. Otherwise register the page explicitly with st.Page (unique URL). Streamlit Community Cloud can use your current app.py; standalone deploy uses live_b_app.py. The bundled historical sample is available immediately; provider snapshots need a local acquisition job or remote publishing config.

## Step 6: dynamic scheduled updates (two clients)

The acquisition CLI does NOT run as a network task on each browser rerun. Active-view auto-reload checks published snapshots every 5 min; local store root defaults to data/model, configurable through LIVE_B_DATA. Keep one writer for a data root, schedule the CLI and export every 6 hours as appropriate for provider releases, and monitor failure logs. A stale-time banner triggers above 12 hours; thresholds are engineering defaults, not meteorology standards.

The scheduled workflow live-grid-refresh.yml.example (rename to .yml to enable) demonstrates automatic NOAA acquisition with downloadable GitHub Actions artifacts. It is not itself public hosting. Keep disabled if not desired.

Optional NOAA-only **public** GitHub Pages: Settings > Pages > Source: GitHub Actions (confirm repository eligibility and public visibility), rename `.github/workflows/live-grid-pages.yml.example` to `.yml`, and run the workflow. It creates a site/ directory with validated manifest, immutable NPZ snapshots and KML/KMZ files. This example has not been deployed. Confirm workflow and deployed URL using GitHub UI. Do not publish credentials or private/licensed restricted datasets. Pages app URLs are not verified here. Use actual returned Pages URL; if your repo has a normal project site, it may look like:
```text
https://gdnaren14.github.io/global-earth-streamlit-naren/manifest.json
https://gdnaren14.github.io/global-earth-streamlit-naren/kml/wind.kmz
```
Set Streamlit Cloud secrets (or an environment variable) `LIVE_B_MANIFEST_URL` to the actual HTTPS manifest URL, e.g.:
```toml
LIVE_B_MANIFEST_URL = "https://YOUR-PAGES-HOST/YOUR-PROJECT/manifest.json"
```
Then Provider snapshots mode uses the remote model-only manifest and validates downloads. Public publisher is for NOAA only in this example. It has no authorization for private remote data. The remote client accepts only an admin-configured origin (not end-user URL input); it validates checksums, not a cryptographic signature, so trust the publisher. Failed remote requests show unavailable, not fabricated data. Host CAMS privately or add proper reviewed redistribution/attribution if permitted.

Create a NetworkLink in page 35 or via CLI:
```bash
python -m live_b.cli networklink https://YOUR-PAGES-HOST/YOUR-PROJECT/kml/wind.kmz --out wind_live.kml --interval 1800
```
Open the generated .kml in Google Earth Pro. NetworkLink refreshes while the program/link is active, assuming the public URL is reachable and files update. A manual file download is a frozen snapshot. Scheduled Pages updates and remote browser/KML integration are pending acceptance.

## Sources
- NOAA GFS AWS public distribution: https://registry.opendata.aws/noaa-gfs-bdp-pds/
- NOAA GFS / GFS-Wave inventories: https://nomads.ncep.noaa.gov/ and https://www.nco.ncep.noaa.gov/pmb/products/wave/
- CAMS: https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts
- ECMWF surface PM metadata: https://confluence.ecmwf.int/pages/viewpage.action?navigatingVersions=true&pageId=473853135
- KML reference: https://developers.google.com/kml/documentation/kmlreference/
- Natural Earth public-domain coastline: https://www.naturalearthdata.com/about/terms-of-use/ ; repository data ne_110m_coastline.geojson https://github.com/nvkelso/natural-earth-vector
- Streamlit docs: https://docs.streamlit.io/
- GitHub Pages workflows: https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages

## Scientific and engineering limitations
Nearest-source cell sampling preserves source masks but not conservative area averages or a high-resolution shoreline. Regional, curvilinear and reduced Gaussian grids are intentionally rejected. No interpolation across undefined data; no sensor validation. Explicit time metadata is indispensable; selected layer valid time may not match others. Plotly display decimates only very dense grids. Canvas trajectories are visual accelerated advection of a frozen field, not a time-evolving fluid solver. The synthetic PM fixture contains constants solely for unit checks. Browser AppTest exercises server-side rendering flow; browser Canvas animation, Edge graphics, Google Earth Pro visual rendering and GitHub online workflows have not been executed. On Windows scientific dependencies may need WSL.

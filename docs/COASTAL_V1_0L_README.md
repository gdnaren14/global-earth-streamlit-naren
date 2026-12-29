# COASTAL-V1.0L — Marine Fisheries, Aquaculture & Ocean Productivity Digital Twin
Companion to COASTAL-V1.0K. Twelve additional Streamlit pages numbered 509–520 (CH109–CH120), 11 KMZ geographic layers, 2 KML indexes, validated source archives, scheduled acquisition and CPU maps. The complete package is a cumulative snapshot based on V1.0K; the patch adds this release and replaces root app.py only. It does not include any unrelated files that may have been added independently to your GitHub repository.

## Scientific components
- CH109: FAO published global marine/inland capture totals plus World Bank annual capture charts/country reference map.
- CH110: CMFRI exact mainland 2023–24 state data plus rounded 2024–25 national headline separately.
- CH111: Karnataka 2023/24 exact/2025 rounded landing estimates and dated regional SST.
- CH112: NOAA chlorophyll-a maps and explicit uncalibrated uniform-layer calculation; not measured NPP.
- CH113: independent daily SST and chlorophyll maps; links to official INCOIS PFZ, no generated fishing recommendations.
- CH114: fixed longitude-window SST contrast by latitude band. Positive offshore-minus-eastward contrast alone does not establish upwelling.
- CH115: synthetic four-box carbon transfer, conserved mass; no prediction of fish populations.
- CH116: annual national aquaculture statistics plus session-local validated CSV site import.
- CH117: user-specified temperature threshold mask, no species-specific habitat suitability estimate.
- CH118: WOA23 climatological oxygen at six depths; optional approximate mg/L, no live sensor feed.
- CH119: national/territory annual capture and aquaculture data and download.
- CH120: valid-through status, manual refresh, downloadable Google Earth layers and network link.

## Installation into existing GitHub repo
Repository: https://github.com/gdnaren14/global-earth-streamlit-naren
Extract the Upgrade Patch on Windows, not the zip itself. Preserve relative directory names when copying. Merge folders; do not delete older pages. Replace root app.py with the updated file after backing up local custom changes.
 
```
global-earth-streamlit-naren/
  app.py
  requirements.txt                       # existing; already has needed dependencies in V1.0K
  requirements-coastal-v10l.txt
  live_engine/coastal_v10l/*.py
  pages/509_*.py ... 520_*.py
  data/coastal_v10l/archive/*.json
  data/coastal_v10l/archive/natural_earth_coastlines.geojson
  google_earth/coastal_v10l/*.kmz
  google_earth/coastal_v10l/*.kml
  scripts/update_coastal_v10l.py
  tests/test_coastal_v10l.py
  docs/COASTAL_V1_0L_README.md
  .github/workflows/update_coastal_v10l.yml
```

Root requirements.txt must include streamlit>=1.37, numpy, pandas, matplotlib and netCDF4. Keep prior requirements and append missing dependencies (do not replace with the smaller V1.0L list). The full cumulative archive retains existing versions and all prior tracked files. On GitHub use the main branch, not a commit-specific URL. If uploading via browser, create missing directories with Add file > Create new file using a path containing slash(es); upload files into correct folders. Git CLI is easiest for nested files. After extraction into local checkout, `git status`, `git add app.py pages live_engine data google_earth scripts tests docs .github/workflows requirements-coastal-v10l.txt`, `git commit -m "Add COASTAL-V1.0L"`, `git push`. Review diff first. Streamlit Cloud: select app, Manage app > reboot only if not refreshed. Main file: app.py. On sidebar locate Coastline & Coastal Monitoring or search page name on home page. All 12 pages use CPU rendering; no Cesium/WebGL requirement.
 
## Local run
Python 3.12 recommended; use isolated environment. From cumulative repo root:
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
```
 
## Dynamic refresh
In GitHub Actions select **Refresh fisheries and ocean productivity** > Run workflow (main). This runs independently from other update workflows. No Copernicus credentials needed. Daily scheduled ocean refresh 04:26 UTC (09:56 IST); weekly annual check Monday 04:56 UTC (10:26 IST). GitHub scheduled execution may be delayed. Allow workflow Contents write and branch rules to permit bot commits if desired. If branch requires PR, use a manual approved PR; do not disable security just to force publishing. Check Actions log and commit. Data snapshots under data/coastal_v10l/latest will be published only after validation. Failed sources preserve old data. On Streamlit CH120 offers one provider refresh; filesystem cache on Cloud is ephemeral, so use Actions for durable refresh.
```powershell
python scripts/update_coastal_v10l.py --ocean-only
python scripts/update_coastal_v10l.py --annual-only
python scripts/update_coastal_v10l.py --export-only
```
 
## Google Earth Pro
Extract standalone Google Earth Pro package unchanged; open google_earth/coastal_v10l/local_index.kml from File > Open; check desired layer. The .kmz files each contain doc.kml (do not extract it into Github separately). For GitHub upload them under google_earth/coastal_v10l/ and open live_network.kml; refresh interval 3600 s. NetworkLinks use public raw GitHub URLs with main branch assumed. If repo private or changed, offline local index works without authentication; edit URLs for different branch/owner. No network link is assumed working until uploaded and accessible.
Standalone regeneration: install requirements-coastal-v10l.txt, run scripts/update_coastal_v10l.py --export-only from extracted root. The offline GE package does not require previous V1.0K files.

## Limitations
Statistics are historical publication dates; annual landings are not fish stock, catch location, abundance or effort. OISST is daily blended analysis (preliminary can be revised); chlorophyll is a sparse satellite pigment retrieval, not directly measured productivity. WOA oxygen is not live. PFZ research is not an operational advisory. Food-web and habitat thresholds are simplified educational scenarios; no operational habitat/stock, farm treatment or fishing forecast. No WebGL, external tokens, surveillance or private data. The release has not been deployed to your GitHub/Streamlit itself.

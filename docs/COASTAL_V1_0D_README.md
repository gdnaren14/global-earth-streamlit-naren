# COASTAL-V1.0D — Advanced Watershed, Dam Hydraulics and Real-Time Flood Inundation Analysis
Research-only prototype. The numerical inundation/change analysis requires authorized preprocessed satellite masks, and is not a validated flood forecast. No dam-control functions or safety guidance. Extends COASTAL-V1.0C.

## Install and deploy
1. Download/extract COASTAL_V1_0D_Upgrade_Patch.zip. Copy its **contents** into the existing global-earth-streamlit-naren repository (main branch). Do not upload the ZIP itself or make an extra wrapper folder. Back up your own app.py and preserve unrelated files. If previous releases are missing, use the cumulative ZIP; it includes the released V1.0C baseline, not a current clone of your GitHub.
2. Root: replace app.py; merge requirements.txt if you have custom dependency lines. Keep requirements-coastal-v10d.txt at root. Earlier files stay in place.
3. pages/413_*.py–424_*.py -> pages/; live_engine/coastal_v10d/ -> live_engine/coastal_v10d/; data/coastal_v10d/ -> data/coastal_v10d/; google_earth/coastal_v10d/ -> google_earth/coastal_v10d/. Copy scripts/, tests/, docs/ and .github/workflows/ contents into matching paths.
4. Commit to main. In Streamlit Community Cloud, use app.py as main file, Python 3.12 recommended. Reboot after deployment if the sidebar is stale. Navigate to **Coastline & Coastal Monitoring**, pages 413–424. Cumulative package registers 240 scripts, 55 coastal pages (370–424). Existing seismic, tectonic, weather, astronomy etc. groups retained. Extra custom repository pages will also be discovered if valid. File detection/syntax checks alone do not validate runtime.
5. Local Windows:
   ```powershell
   python -m pip install -r requirements.txt
   python -m streamlit run app.py
   ```

## CH013–CH024
| ID | Page | Method |
|---|---|---|
| CH013 | 413 DEM Watershed Delineation | Selected outlet, upstream D8 cells, spherical area; real coarse ETOPO archive or upload |
| CH014 | 414 River Flow Direction and Accumulation | Steepest downhill neighbor; log area, gradient, terminal classification, arrows |
| CH015 | 415 Catchment Drainage Network | Area-threshold grid-cell flow links and KMZ |
| CH016 | 416 Reservoir Storage Elevation Curves | Nondecreasing user survey storage curve, piecewise-linear interpolation without extrapolation |
| CH017 | 417 Reservoir Water Balance | Interval mean inflow/outflow, net surface volume, cumulative change, optional measured residual |
| CH018 | 418 River Hydraulic Reference Simulation | Manning uniform trapezoidal reach; assumed geometry/roughness, generic scenario only |
| CH019 | 419 Sentinel-1 SAR Flood Mapping | Real CMR metadata, authorized normalized before/after water classes or calibrated dB and quality mask; candidate change and paired valid coverage |
| CH020 | 420 Satellite Reservoir Surface Area | Real OPERA DSWx-HLS catalogue, authorized paired masks clipped to common ROI, paired water area and change |
| CH021 | 421 NASA SWOT Rivers and Lakes | Real RiverSP/LakeSP Version D catalogues, authorized feature observations CSV, explicit quality filtering |
| CH022 | 422 Western Ghats Extreme Rainfall | Saved ERA5 2025 point histories, on-demand archive or upload, empirical p95/p99 and rolling sums with missing-day gaps |
| CH023 | 423 Historical Flood Extent Database | Actual dated VIIRS rendered imagery, on-demand WMS by date/region, queryable SQLite/CSV download with optional user catalogue |
| CH024 | 424 Integrated Hydrological Digital Twin | Source status, refresh reports and module inventory; integrates navigation with prior coastal tools |

## Model limitations
D8 distance accounts for latitude and actual axis spacing. Each valid positive land cell contributes spherical cell area. Strict downhill routing produces no cycles; terminals conserve cell count/area. No depression filling, flat routing, stream burning or explicit below-sea-level land. Boundary inflows unknown. The 81×101 sample covers about 11.5–15.5°N and 73.5–78.5°E. Sampling spacing 0.05° is about 5.5 km, unsuitable for real channel geometry or street-level flooding. The largest computed watershed and the blue link network are model artifacts, not surveyed river or reservoir catchments. Use a conditioned local DEM and validated hydrography for research at higher resolution.

Reservoir curve: S(h) is linear between surveyed adjacent points, no extrapolation; consistent vertical reference and storage units required. Interval balance: dS=(I−O)×duration_seconds+net_surface_m3; optional observed residual = observed−calculated. No reservoir capacity limit, gate physics, release optimization or operational advice. Manning reference Q=(1/n) A R^(2/3) √S, A=h(b+zh), R=A/[b+2h√(1+z²)], uniform flow, friction slope assumed; no floodplain, unsteady, backwater or dam-failure solver. See https://pubs.usgs.gov/of/1996/0226/report.pdf .
Satellite water change: both dates must use the same grid, common extent and classification/masking basis. Areas sum spherical geographic cell areas (km²). SAR threshold is a selectable heuristic only. Low backscatter may be unrelated to inundation, and vegetated/urban floods may be missed. No operational hazard interpretation. No raw SAR processing, projected GeoTIFF reprojector, or calibration claimed. SWOT accepted flag values are user-supplied after checking the specific product version; mixed vertical references cannot be charted together. Real measurement files must be obtained externally. No synthetic replacement for missing measurements.
Rain: empirical quantiles of the selected available daily sample; rolling total only when the whole window is valid. No return period or flood probability inferred. NASA rendered imagery not a numerical raster; a valid PNG can contain blank or missing coverage. Historical archive includes metadata for one actual image, not a comprehensive global flood-event inventory. Imported archive data are session-local; download a SQLite file to preserve them yourself.

## Connect providers
NASA Earthdata: create account at https://urs.earthdata.nasa.gov/ ; search the catalogue at https://search.earthdata.nasa.gov/ using exact product names in README_DATA.md. Use the matching provider browse/download service and honor data terms.
- Page 419: Sentinel-1 DSWx-S1. Select region/date in Query NASA CMR. Download authorized product using Earthdata credentials outside the app. Normalize QA water masks or calibrated coregistered dB with the paired grid template and source granule IDs. Use page 419 download CSV/KMZ.
- Page 420: OPERA DSWx-HLS optical masks. Use appropriate classification/quality codes and consistent reservoir ROI; blank uncertain/cloud cells. Do not convert rendered browse colors into measurements.
- Page 421: select SWOT rivers or lakes, use CMR search for matching catalogue records. Extract permitted reach/lake measurement attributes (WSE m, area km², discharge m³/s only when available), preserve feature/granule ID, UTC, quality flag and vertical datum. CSV template is synthetic schema. Enter product-specific accepted flags. Never upload secrets.
- Page 422: pick saved ERA5 or new historical query. From/through UTC dates ≤366 days, latest endpoint date ≥7 days behind current date. Results preserve requested and actual returned grid coordinates.
- Page 423: select date and region and fetch VIIRS WMS, optionally download returned KMZ. No guaranteed latest image or coverage.

## Scheduled refresh
Copy .github/workflows/coastal_v10d_refresh.yml to root-relative .github/workflows/. In GitHub Actions choose **Refresh coastal satellite catalogue**, Run workflow. Runs approximately every 12 hours (minute 23 UTC), updates the four CMR metadata JSONs + status and SHA-256 manifest under data/coastal_v10d/latest/. It does not download restricted product files or compute a forecast. Workflow needs repo write permission/branch policy permitting push, and public API access. No new credentials needed for CMR metadata. Previous files retained on provider failures. Local:
```powershell
python scripts/update_coastal_v10d.py
```
To refresh archived full 2025 ERA5 sample along with catalogue, run `python scripts/update_coastal_v10d.py --archive --annual` locally. Archive metadata retains UTC retrieval dates. Prior C coastal GloFAS and marine workflows unchanged.

## Google Earth Pro (independent ZIP)
Extract separately. Use File > Open, select google_earth/coastal_v10d/coastal_watershed_atlas.kml. This local NetworkLink references six sibling KMZ files: regional terrain, selected watershed, flow accumulation, drainage network, archived VIIRS imagery and ERA5 point percentiles. Keep the files together, or open a KMZ directly. These are archive/research overlays, not a continuous flood feed. Prior C dynamic river-discharge gateway remains in the cumulative Streamlit package.
Rebuild locally with:
```powershell
python -m pip install -r requirements-coastal-v10d.txt
python scripts/build_coastal_v10d_exports.py
```
Authorized normalized data export:
```powershell
python scripts/export_coastal_v10d.py water my_water_pair.csv output.kmz --source "Product/version; dates; granules; mask method"
python scripts/export_coastal_v10d.py swot my_swot.csv swot.kmz --source "Product/version; UTC; vertical datum" --flags 0
```
Only use flag 0 in the second example if your product's documentation confirms it is an accepted flag. The CLI also supports terrain, watershed, network and sar. Non-geographic reservoir reference calculations export CSV from the Streamlit page instead of inventing a geographic location. Native Google Earth rendering and cloud deployment were not performed here.

## Verification
From cumulative repo root:
```powershell
python -m unittest discover -s tests -p "test_*.py"
python tests/smoke_streamlit_coastal_v10d.py
python tests/smoke_coastal_v10d_interactions.py
```
See COASTAL_V1_0D_Verification.txt for measured outcomes and remaining scientific limits. All CSV templates are synthetic examples. See data/coastal_v10d/README_DATA.md for reviewed provider links and archive provenance.

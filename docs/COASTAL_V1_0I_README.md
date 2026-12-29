# COASTAL-V1.0I — Coastal Geomorphology Digital Twin

Upgrade from COASTAL-V1.0H. Adds CH073–084 / pages 473–484. The cumulative archive contains 300 page scripts and 115 coastal page scripts (370–484). Existing code is retained except the root navigation app.py. Direct data retrieval and quality checks are separated from educational computations.

## Module inventory
| ID | Page | Purpose |
|---|---|---|
| CH073 | 473 | Historical global shoreline transect rates and filter |
| CH074 | 474 | Indian heritage transects (Sundarbans only) |
| CH075 | 475 | Karnataka relief and offshore forecast cells |
| CH076 | 476 | Mangaluru paired-scene waterline screening |
| CH077 | 477 | Hypothetical estuarine mixing and flushing proxy |
| CH078 | 478 | Authorized paired discharge/SSC CSV and flux equation |
| CH079 | 479 | Signed alongshore wave-power sensitivity |
| CH080 | 480 | Actual ETOPO relief, cross-shore and broad-slope profiles |
| CH081 | 481 | Modeled offshore wave-energy timeline |
| CH082 | 482 | Sentinel-2 water classification (SCL and strict NDWI) |
| CH083 | 483 | Single-indicator threshold exploration, not validated CVI |
| CH084 | 484 | Data overview, refresh, downloadable Google Earth atlas |

## GitHub / Streamlit Cloud
1. Keep a backup or branch. Download and extract COASTAL_V1_0I_Upgrade_Patch.zip. Use the cumulative archive only if starting with a new checkout; it is the verified prior H archive plus this patch, not a clone of the current remote repository.
2. Place extracted contents at the repository root, **do not upload the ZIP or enclosing folder**. The ZIP includes root app.py, requirements-coastal-v10i*.txt, live_engine/coastal_v10i/, pages/473_* through 484_*, data/coastal_v10i/, google_earth/coastal_v10i/, scripts/, tests/, docs/, and .github/workflows/.
3. Replace root app.py. Keep the existing root requirements.txt and add any missing: streamlit>=1.37, numpy, scipy, pandas, matplotlib>=3.7. (Cumulative archive already has these.)
4. GitHub browser: use Code → main → Add file → Upload files for each top-level folder's files at the exact path. More reliable on Windows: clone repo with GitHub Desktop, copy the extracted folders into checkout, commit and push.
5. Streamlit Community Cloud: select repo, main branch, file app.py. Use Python 3.12. Manage app → Reboot. Expand **Coastline & Coastal Monitoring** (or search home for Mangaluru Shoreline Change).
6. For automatic refresh: verify .github/workflows/coastal_v10i_refresh.yml exists on main (not inside pages/). GitHub → Actions → Refresh coastal geomorphology wave forecast → Run workflow. Grant repository Actions workflow write permissions if necessary. The cron executes at minute 49 every 6 hours UTC (scheduled time not a provider guarantee). The job validates model samples and publishes latest/wave.json and KMZ layers. No keys required for public Open-Meteo noncommercial API under applicable terms; commercial usage may require an appropriate subscription. No satellite acquisitions scheduled. Errors retain the prior published files.
7. For local test:
   ```bash
   python -m pip install -r requirements-coastal-v10i.txt
   python -m unittest discover -s tests -p 'test_coastal_v10i.py'
   streamlit run app.py
   python scripts/update_coastal_v10i.py
   ```
   Existing app may need full root requirements.txt. Manual button on page 484 refreshes local instance and not repository. To test refreshed layer in Google Earth, use scheduled script to regenerate KMZ files.
   
## Google Earth Pro
Extract COASTAL_V1_0I_Google_Earth_Pro.zip. Open google_earth/coastal_v10i/doc.kml in Google Earth Pro. This atlas references the nine adjacent KMZ files; do not move doc.kml alone. Enable individual layers in Places. For updates upload the full google_earth/coastal_v10i/ directory to your repo and open live_network_links.kml (six-hour refresh interval, public GitHub raw URLs). For private repos or non-main branch, these links need separately authorized hosting or changing URLs. Historical layers do not become observations through refresh. Use build_coastal_v10i_kmz.py for local generation. Google Earth Pro GUI was not executed; KMZ XML, coordinates and links are programmatically checked.

## Data and calculations
Read data/coastal_v10i/README_DATA.md. 2019-12-18 and 2025-12-13 Sentinel-2 scenes over Mangaluru; SCL connected ocean waterline candidates in fixed UTM rows, 760 matched rows in bundled scenes. A zero median is not evidence that the coast did not change. Individual rows may identify structures, islands or harbour/estuary channel boundaries; no claim of erosion rate. Strict NDWI screens negative reflectance; with current catalog offset, no matching rows; default uses actual SCL classifications instead.
ETOPO positive-up sampled relief; broad slope is arctangent of finite-difference gradient. No local nautical depths.
Deep-water wave-power proxy in kW/m = 1025*g²*Hs²*T/(64π*1000), mean period used in place of energy period. Signed alongshore proxy = P*sin(theta)*cos(theta), theta wrapped direction-from minus hypothetical seaward normal; |theta|>90° omitted. No sediment transport mass estimate.
Conservative two-end-member freshwater fraction = (ocean salinity - mixture salinity)/(ocean salinity - river salinity); V/Q/86400 days is an elementary timescale only.
Suspended load instantaneous equivalent t/day = 0.0864 Q(m³/s) C(mg/L); not a daily integrated load. USGS queries returned no usable local records; the import template contains headers only. For real data supply authorized station observations with paired timestamps; bedload excluded.
Vulnerability screen applies only a user-selected power threshold to model cells, not a weighted CVI or coastal safety prediction.

## Optional satellite asset rebuild
Install requirements-coastal-v10i-satellite.txt. The source_metadata directory includes original STAC replies with exact selected IDs, source URLs and provider raster scale/offset. Run:
```bash
python scripts/crop_coastal_v10i_sentinel.py data/coastal_v10i/source_metadata
```
The script uses TLS-verified HTTP Range requests for only the relevant GeoTIFF tiles and preserves numeric pixel values. Review resulting metadata and checksum before copying mangaluru_pair.{npz,json} into archive. To rebuild all historical archive snapshots from original inputs, acquire the exact raw CSV/JSON inputs named in source_metadata/acquisition.json plus bathy_alt.csv from ETOPO URL in providers.py, then run scripts/rebuild_coastal_v10i_reference.py RAW_DIRECTORY. Re-acquisitions may differ; do not overwrite baseline reference data without documenting versions.

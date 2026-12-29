# COASTAL-V1.0O — Marine heatwaves and ocean climate digital twin

Incremental release for global-earth-streamlit-naren, based on V1.0N.
CH145–156: 12 new page scripts (545–556); cumulative package: 372 scripts, 187 coastal.
The new IOD page has the unique filename 552_Live_Indian_Ocean_Dipole.py to avoid a duplicate inferred Streamlit URL with page 438.

## Deploy to GitHub / Streamlit Cloud

1. Back up your repository and root app.py.
2. Download and extract the Upgrade Patch ZIP locally. Upload its CONTENTS (not the ZIP or its containing folder) to the root of your main branch. Preserve the directory hierarchy. Replace root app.py with the new navigation file. Keep your existing pages and modules.
3. If creating a fresh candidate, extract the cumulative Streamlit ZIP instead. It contains the previous V1.0N baseline plus this patch; it is not a copy of your separately edited GitHub repository.
4. Verify requirements.txt includes packages listed in requirements-coastal-v10o.txt. The cumulative root requirements already includes these packages. Install the latter for the standalone new modules.
5. Local launch (Python 3.11 recommended):
   python -m pip install -r requirements.txt
   streamlit run app.py
6. In Streamlit Cloud deploy your main branch with main file app.py. If already deployed, commit all files and reboot the app from Manage app. Open Coastline & Coastal Monitoring, or search for Marine Heatwave, ENSO, or Dipole in Home.
7. In GitHub Actions, run "Update marine heatwaves and ocean climate". Workflow path .github/workflows/update_coastal_v10o.yml. Schedule: 03:40 UTC / 09:10 IST daily (GitHub may delay scheduled jobs). Workflow needs contents:write and branch permissions to publish snapshots. No Copernicus credentials required for the providers used here. GitHub scheduled workflows run on the default branch.
8. Manual update: python scripts/update_coastal_v10o.py
   Export existing data without network: python scripts/update_coastal_v10o.py --export-only
   Unit tests: python -m unittest discover -s tests -p test_coastal_v10o.py
   UI tests: python scripts/test_coastal_v10o_ui.py (from cumulative root).
   Each acquisition group is isolated; failed retrievals do not replace validated data. Archive data remains usable. Check provider-specific dates and errors, not merely retrieval time. Historical daily snapshots may be preliminary; no automatic historical revision or archive pruning.

## Placement
- app.py, requirements-coastal-v10o.txt: repository root.
- pages/545_*.py through pages/556_*.py: pages/
- live_engine/coastal_v10o/: Python package under live_engine/
- data/coastal_v10o/: archive and status metadata; refresh creates latest/ as needed.
- google_earth/coastal_v10o/: KMZ layers and KML index files.
- scripts/: update and verification tools.
- tests/: unit tests.
- .github/workflows/update_coastal_v10o.yml: GitHub workflow.
- docs/: this manual.

Repository: https://github.com/gdnaren14/global-earth-streamlit-naren
Actions: https://github.com/gdnaren14/global-earth-streamlit-naren/actions

## Google Earth Pro
Extract the Google Earth Pro ZIP to a local folder, preserving its paths.
Open google_earth/coastal_v10o/local_index.kml (or an individual KMZ) through File > Open.
Enable one theme at a time. Point symbols show sampled observations, not a filled/interpolated raster.
The geographic index-region polygons are reference areas, not current weather.
For automatic refresh, publish google_earth/coastal_v10o/ on your public main branch, open live_network.kml; the links assume the above repository and public raw.githubusercontent.com URLs. Updates fetch only published snapshots; this is not second-by-second telemetry. No desktop Google Earth rendering test was performed.

## Data and scientific scope
See data/coastal_v10o/README_DATA.md. The seven historical frames are actual NOAA data from 17–23 December 2026, inclusive. Global samples are every 2 degrees; regional samples use the native 0.25-degree OISST grid, mapped to nearest CRW 0.05-degree cell. Missing values remain masked. For duration, only >=5 days without provider uncertainty is labelled established; 1–4 day cells are candidates and flagged uncertainty is shown separately. These mappings are not event warnings. Individual daily intensity categories and event duration are different quantities.

ONI and RONI are distinct three-month index series; historical ONI episode analysis uses at least five consecutive overlapping seasons at or beyond +/-0.5 C. RONI is NOAA CPC's operational index; consult the official CPC discussion for current ENSO status. The DMI history is a monthly west-minus-southeast Indian Ocean index.

Rainfall: the intended GPCP download timed out. The archive uses NASA POWER PRECTOTCORR at four fixed Central India sites, monthly mean mm/day converted into monthly totals using actual calendar days, then equal-site mean of June–September totals. It is not all-India or IMD rainfall. The comparison aligns annual JJAS precipitation with corresponding index values using the displayed definitions and year selection; Pearson correlations are descriptive, not causal or forecast-validation evidence. The model does not predict disasters or issue official warnings.

The seven-day sample, 2-degree density and four-site rainfall substitution are release choices to keep the Community Cloud package manageable. Live acquisitions ran successfully with the providers for the packaged snapshot, but deployment and Google Earth Pro on your device were not tested.

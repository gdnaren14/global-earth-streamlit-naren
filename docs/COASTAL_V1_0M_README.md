# COASTAL-V1.0M — Marine Biodiversity, Protected Areas & Coastal Conservation
12 additional Streamlit applications (521–532 / CH121–CH132) and 13 Google Earth KMZ layers. Cumulative baseline V1.0L. CPU geographic rendering, no Cesium/WebGL. Historical reporting and dated provider products clearly distinguished.
 
## Scientific applications
1. Regional/global OBIS reporting coverage: 521–523; historical cutoff 2020-12-31, three queries; reported taxonomic counts.
2. Marine protected areas: 524; WDI country percentages, NOAA US public inventory reference sites, simplified California boundary example. No global or India-wide geometric MPA boundary dataset.
3. Coral: 525; historical Scleractinia coverage and dated NOAA CRW satellite heat-stress categories.
4. Mangroves: 526; GMW v3 historical country series and separate v4 baseline, FSI Karnataka district assessment.
5. Seagrass: 527; four representative groups, official UNEP-WCMC external dataset link; not complete bed geometry.
6. Marine mammal and turtle research: 528–529; historical broad taxon cells, decadal sea turtle record totals; no animal tracking or routes.
7. Broad taxon selector: 530; fish/coral/cetacean/turtle/seagrass historical coverage only.
8. Conservation analysis: 531; WDI country time series, overlap-aware hypothetical coverage area calculator.
9. Integrated dashboard: 532; provenance, status, refresh, downloadable KMZs and network links.

## Repository installation
Extract the upgrade patch in your local checkout of https://github.com/gdnaren14/global-earth-streamlit-naren (main branch). Merge directories and retain existing pages and code; back up existing customized root app.py. Replace root app.py with supplied updated file. Complete cumulative ZIP contains prior released files, not unrelated changes independently added to your GitHub. The patched app dynamically registers 348 pages including 163 coastal.
 
```text
global-earth-streamlit-naren/
  app.py
  requirements.txt                       # existing cumulative dependencies
  requirements-coastal-v10m.txt
  live_engine/coastal_v10m/*.py
  pages/521_*.py ... 532_*.py
  data/coastal_v10m/archive/*.json
  data/coastal_v10m/source_metadata/*
  google_earth/coastal_v10m/*.kmz
  google_earth/coastal_v10m/*.kml
  scripts/update_coastal_v10m.py
  tests/test_coastal_v10m.py
  docs/COASTAL_V1_0M_README.md
  .github/workflows/update_coastal_v10m.yml
```
 
Keep prior root requirements.txt; append any missing packages from requirements-coastal-v10m.txt. In GitHub upload nested files preserving paths or use Git. Review changes, commit and push to main. Streamlit Cloud reads root app.py. On Home, open **Coastline & Coastal Monitoring** or search for application names. If required use Manage app > Reboot. No API keys needed for these public integrations.
 
## Local execution (Windows)
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
```
Recommended Python 3.12. UI smoke script scripts/test_coastal_v10m_ui.py runs with the cumulative app from repository root.
 
## Dynamic acquisition / cloud
After uploading workflow, Actions > **Refresh marine biodiversity and conservation** > Run workflow > main. Scheduled NOAA reef refresh daily at 04:38 UTC (10:08 IST), historical OBIS backfill and WDI annual-release check Mondays 05:18 UTC (10:48 IST), may be delayed by GitHub. OBIS always has fixed pre-2021 cutoff. No recent wildlife positions. Publication of latest JSON and regenerated KML/KMZ requires Contents write and branch permissions. Do not disable branch protection to force commits; use an approved PR when required. Streamlit page 532 supports manual refresh; local cloud disk is ephemeral, GitHub workflow is durable. Upstreams may fail; validated prior archive retained and status reported.
```powershell
python scripts/update_coastal_v10m.py --reef-only
python scripts/update_coastal_v10m.py --historical-only
python scripts/update_coastal_v10m.py --export-only
```
 
## Google Earth Pro (standalone)
Extract the Google Earth Pro ZIP; open google_earth/coastal_v10m/local_index.kml and tick layers. For refresh via the repository, upload all KMZ files and live_network.kml to google_earth/coastal_v10m/. NetworkLinks assume public raw GitHub repository and main branch, refresh interval 3600 seconds, and require upload before use. If repo private, use local index without credentials. Each KMZ contains doc.kml (do not separately upload its internal doc.kml). OBIS files also embed credits_*.json for attribution. Standalone re-export: install requirements-coastal-v10m.txt, run scripts/update_coastal_v10m.py --export-only.

## Scientific and licensing limitations
Noncommercial research/education use for OBIS-derived layers; review individual contributor rights, cite all data sources, retain credits. Some provider citation/rights strings missing, and global/fish provider declared dataset counts differ from unique returned entries (record totals exactly reconcile). See data/coastal_v10m/README_DATA.md. Observation-report counts are not abundance, habitat range, species discovery completeness or conservation success. MPA coverage percentages and US administrative boundaries have different scopes; source legal documents prevail. NOAA CRW is satellite heat stress and station markers, not wildlife observations. No direct GitHub/Cloud deployment or desktop Google Earth launch occurred.

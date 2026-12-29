# COASTAL-V1.0J Coastal Ecosystem and Marine Water Quality Digital Twin
Upgrade to the COASTAL-V1.0I baseline. Adds CH085–CH096 (pages 485–496). Cumulative release targets 312 registered page files, including 127 coastal pages (370–496). The root app.py discovers nonempty, syntactically valid numbered pages with unique routes; it cannot guarantee every legacy page's external dependencies or data availability.

## Install on your existing repository
1. Open https://github.com/gdnaren14/global-earth-streamlit-naren/tree/main.
2. Extract COASTAL_V1_0J_Upgrade_Patch.zip locally. Copy its CONTENTS into the repository root: app.py, pages/, live_engine/, data/, google_earth/, scripts/, tests/, docs/, .github/workflows/ and the two requirements files. Do not create a nested package directory. Merge existing folders; replace root app.py. Do not delete older files.
3. If installing a complete fresh copy, extract COASTAL_V1_0J_Cumulative_Streamlit.zip into a local folder and merge with your repository, preserving later personal modifications. Root requirements.txt is inherited unchanged.
4. Prefer GitHub Desktop or git for many files. For command-line git, from the local repository root run git status, inspect the changes, then git add app.py pages live_engine data google_earth scripts tests docs .github requirements-coastal-v10j.txt requirements-coastal-v10j-raster.txt; git commit -m "Add COASTAL-V1.0J ecosystem monitoring"; git push origin main.
5. Streamlit Community Cloud: https://share.streamlit.io/. Use the existing app or deploy main / app.py with Python 3.12 and root requirements.txt. Reboot from Manage app if needed. Sidebar should have Coastline & Coastal Monitoring. Search home for Mangrove, Chlorophyll or Coastal Ecosystem. The new pages render CPU maps without Cesium/WebGL.
6. Local testing (Python 3.12): pip install -r requirements-coastal-v10j.txt; streamlit run app.py. The independent requirements cover the new pages only; install the cumulative root requirements.txt for the older pages. Run python -m unittest discover -s tests -p 'test_coastal_v10j.py'.

## Directory placement
- app.py at repository root.
- pages/485_...py through pages/496_...py in root pages/.
- live_engine/coastal_v10j/ is the scientific package, NOT pages/.
- data/coastal_v10j/archive/ and source_metadata/ store verified historical datasets; latest/ is generated during refresh.
- google_earth/coastal_v10j/ contains all KMZs, local doc.kml and live_network_links.kml.
- scripts/ contains the acquisition/rebuild/export programs.
- .github/workflows/coastal_v10j_refresh.yml must be in the root .github/workflows/ folder.

## Dynamic mode: GitHub Actions
Open https://github.com/gdnaren14/global-earth-streamlit-naren/actions.
Select **Refresh coastal ecosystem satellite products**, Run workflow, branch main, Run workflow. Workflow schedules 03:23 and 15:23 UTC (08:53 and 20:53 IST) each day, subject to queue delays and repository settings. Public NOAA requests require no new secret. GitHub must permit Actions and the workflow's contents:write token to commit on main; branch protection can still prohibit pushes. Check the refresh step and status in data/coastal_v10j/latest/refresh_status.json. The workflow updates KMZs too. No refresh is scheduled for static GMW/FSI versions or retired optical archive datasets. For manual local update, run python scripts/update_coastal_v10j.py. The integrated page supports a manual reef refresh for the current server filesystem; persistence on Streamlit Cloud is not guaranteed. 
Acquisition failures retain the verified prior data, rather than invent replacements. An HTTP failure doesn't indicate no ocean phenomenon.

## Google Earth Pro
Extract COASTAL_V1_0J_Google_Earth_Pro.zip. Open google_earth/coastal_v10j/doc.kml and keep its sibling KMZs in the same folder. This is an offline dataset viewer. Each KMZ also opens independently. To rebuild all layers using the bundled data: pip install -r requirements-coastal-v10j.txt; python scripts/build_coastal_v10j_kmz.py.
For dynamic layers after publication, open live_network_links.kml (six-hour refresh interval). Requires the specified public GitHub raw paths to be reachable; change the network URLs for another public host/repository. A failed refresh should not be interpreted as a new measurement. The static layers linked there retain their historical dates.
The Google Earth package is standalone for data access, analysis and KMZ generation; it includes new page modules but not the full legacy Streamlit navigation app.

## Data
Read data/coastal_v10j/README_DATA.md for dates, source attribution, coverage and scientific limitations. All bundled source datasets are dated. Coral stress is not measured bleaching extent. Kd(490) is not in-situ turbidity in NTU. An elevated chlorophyll screen is not a confirmed harmful algal bloom. Do not use this research tool to infer drinking/bathing-water safety or issue official warnings. No remote deployment or Google Earth Pro GUI execution is claimed.

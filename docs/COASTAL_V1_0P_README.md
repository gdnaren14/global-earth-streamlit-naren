# COASTAL-V1.0P — Cryosphere, Sea Ice and Polar Ocean Digital Twin
Release: 25 December 2026. Baseline: V1.0O. CH157–168; pages 557–568, 384 cumulative page scripts, 199 coastal.

## Install on GitHub / Streamlit
For the user's existing repository use the Upgrade Patch. Extract its CONTENTS to the root of global-earth-streamlit-naren (do not add the ZIP or enclosing release directory). Back up and replace the root app.py, preserve existing pages and all other files. Keep .github/workflows/ hidden directory. The cumulative archive is a fresh candidate using the previously generated V1.0O archive, not a copy of separately edited GitHub files.

Exact placement:
- app.py, requirements-coastal-v10p.txt: root.
- pages/557_* through 568_*: pages/.
- live_engine/coastal_v10p/: Python engine.
- data/coastal_v10p/archive/: provider snapshots and Natural Earth coastline.
- google_earth/coastal_v10p/: 13 KMZ layers, local and network KML indexes.
- scripts/: refresh and AppTest.
- tests/: scientific unit tests.
- .github/workflows/update_coastal_v10p.yml: GitHub workflow.
- docs/: this report and verification.

Python 3.11 recommended. Install existing root requirements plus the supplemental requirements for the new engine:
    python -m pip install -r requirements.txt
    python -m pip install -r requirements-coastal-v10p.txt
    streamlit run app.py
In Community Cloud retain existing app settings (main branch, app.py). New pages use packages already listed in the cumulative requirements.txt; openpyxl is needed for optional offline reference refresh and included in supplemental requirements. Add it to the cloud requirements if running that optional refresh in the deployment. In the sidebar open Coastline & Coastal Monitoring. Use the Home search for Cryosphere, Sea Ice, Glacier, Greenland, Antarctic, or Polar.
  
## Dynamic refresh
Workflow: "Update polar climate and sea ice". On GitHub Actions > Run workflow; scheduled 04:10 UTC / 09:40 IST daily. Scheduling can be delayed. Requires permission for github-actions bot to write to the default branch. No credentials for the public scheduled sources. This refresh requests NSIDC extent CSVs, NOAA recent OISST grids and PIOMAS model feeds. They have independent dates and publication schedules. PIOMAS source may be stale; the software does not invent new values. Old snapshots retained if groups fail. No automatic archive expiration or historical revision.
    python scripts/update_coastal_v10p.py
    python scripts/update_coastal_v10p.py --include-reference
    python scripts/update_coastal_v10p.py --export-only
The second command also downloads fixed version NASA classroom workbook, historical EPA age and WGMS 2026-02-10 release. It does not access private Earthdata or CDS by default. Run automated tests:
    python -m unittest discover -s tests -p test_coastal_v10p.py
    python scripts/test_coastal_v10p_ui.py
The integrated page refresh button fetches data locally in the app session/server workspace; manual updates there are not pushed into GitHub. GitHub Actions is the persistent update pathway and regenerates KMZ outputs.

## Google Earth Pro
Extract Google Earth package; open google_earth/coastal_v10p/local_index.kml using File > Open. Enable appropriate layers in Places. The KMZs contain a local icon graphic and dated sampling points or clearly labelled regional aggregate reference placemarks. Aggregate extent, age, thickness, and sheet mass pins are NOT readings at the pin position. WGMS latest hydrological year map has no artificial exact daily date. Network links: publish full google_earth/coastal_v10p directory to public GitHub main branch and open live_network.kml; hourly KML polling fetches published files, data cadence is not hourly.
Repository: https://github.com/gdnaren14/global-earth-streamlit-naren
Actions: https://github.com/gdnaren14/global-earth-streamlit-naren/actions
Desktop Google Earth rendering and user cloud deployment not tested.

## Scientific interpretation
See data/coastal_v10p/README_DATA.md. Real analyses/estimated fields retain valid dates, source URLs and SHA-256. Global OISST source grid is 0.25 degrees. For both polar regions the package samples every 1 degree poleward of 50 degrees, preserving provider masks. Ice concentration packed data decode to fraction (0.15–1 where present), multiply by 100 for percent. Masked values are not assumed ice-free. Latitude-weighted sampled means are only conditional on valid sample cells and do not equal NSIDC extent. Extent from provider Ice Index v4; source dates independent. Historical monthly means calculated from daily records with coverage threshold, not published monthly means. Least-squares slopes are descriptive only. OISST near-ice estimates may be proxies and preliminary observations revised.
PIOMAS modeled thickness mean over ice thicker than 0.15 m, Arctic only; not local measured thickness. Source records stop February 28 2026 for this download. EPA/NSIDC historical minimum September week age categories end 2015. The age page supports session-only authorized NSIDC-0611 annual NetCDF week×722×722 import, with discrete 0–16,20,21 class validation and native grid rendering (not geographic KML); tested using generated format fixture, not a real provider file. Summary CSV import requires same age class definitions and square-mile units; no interpolation to live age.
WGMS mass estimates hydrological end year; region codes 20 subregions of 19 main GTN-G regions (Southern Andes split in two). 2025 latest native 0.5-degree grid uses jointly finite mass, uncertainties and area. Preserve estimates and 1-sigma uncertainty; glacier mass change excludes main ice sheets; not a disaster forecast. NASA workbook data 2002–2022 relative to April 2002 with per-observation uncertainties; decimal-year axis preserved, mission data gaps not interpolated. No current GRACE direct download, ice-thickness spatial grid, or real authenticated sea ice age grid bundled.

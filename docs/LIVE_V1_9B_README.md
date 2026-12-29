# LIVE-V1.9B — Indian Coastal Cyclone and Landfall Explorer

This is a cumulative extension of the previously delivered LIVE_V1_9A_Cyclone_Landfall.zip.
All 20 prior package files are preserved byte-for-byte; the new files are additive.
The GitHub repository is not modified by this package.

## Install into global-earth-streamlit-naren
Extract the ZIP and merge its directory tree into the repository root, preserving your
existing app.py and any user-modified files. If V1.9A is already installed, upload only
the new paths listed below. If page number 156 is occupied, use the next unused number.
Do not upload the ZIP itself or put live_engine inside pages.

| New path | GitHub parent |
|---|---|
| pages/156_Indian_Coastal_Cyclones.py | pages/ |
| live_engine/india_cyclone_v19b/ | live_engine/ |
| data/india_cyclone/demo/ | data/india_cyclone/ |
| scripts/update_india_cyclones_v19b.py | scripts/ |
| .github/workflows/update_india_cyclones_v19b.yml | .github/workflows/ |
| tests/test_india_cyclone_v19b.py | tests/ |
| google_earth/india_v19b/ | google_earth/ |
| docs/LIVE_V1_9B_README.md and verification/manifest | docs/ |
| requirements-india-cyclone-v19b.txt | repo root (reference) |

The page imports live_engine.landfall_v19a.engine, snapshot and export from the
V1.9A baseline. If not installed, merge those directories and V1.9A tests too.
Append missing dependencies from requirements-india-cyclone-v19b.txt to your existing
root requirements.txt. No app.py replacement. If your app uses manual navigation,
register st.Page("pages/156_Indian_Coastal_Cyclones.py", title="Indian Coastal Cyclones")
in the appropriate existing navigation group. Existing automatic page discovery
should pick up the file if it includes this range. Verify the page in Streamlit.

## First provider run
1. Open the GitHub Actions tab.
2. Select Update Indian coastal cyclones V1.9B.
3. Run workflow on the default/deployed branch with mode=both.
4. The workflow runs the V1.9A and V1.9B regression tests, downloads boundary layers if
   absent, downloads the archive and recently-active tracks, validates and publishes
   only data/india_cyclone/provider/. GitHub bot write permissions/branch rules apply.
5. Subsequent scheduled updates every six hours refresh recently-active tracks only.
   Historical archive refresh is manual (mode=archive or both).
6. Geometry refresh is manual (mode=geometry or refresh_geometry=true).
7. Use the page's provider mode and inspect retrieval timestamp, latest fix time,
   source and available boundary labels. A successful update with zero North Indian
   tracks is valid; it is not an official all-clear.

Local:
```
python -m pip install -r requirements-india-cyclone-v19b.txt
python -m unittest discover -s tests -p "test_*v19*.py" -v
python -m scripts.update_india_cyclones_v19b --mode both
python -m streamlit run pages/156_Indian_Coastal_Cyclones.py
```

## Data source and provenance
- NOAA NCEI IBTrACS v04r01 North Indian archive:
  https://www.ncei.noaa.gov/products/international-best-track-archive
  https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NI.list.v04r01.csv
  Recently-active is same directory with ibtracs.ACTIVE.list.v04r01.csv.
- IBTrACS column definitions (BASIN NI, SUBBASIN AS and BB):
  https://www.ncei.noaa.gov/sites/g/files/anmtlf171/files/2025-09/IBTrACS_v04r01_column_documentation.pdf
  Geographic subbasins are archive codes, not a refined maritime boundary model.
- Natural Earth 1:50m land mask:
  https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-land/
  https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson
- geoBoundaries India ADM1 (gbOpen):
  https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/
  https://www.geoboundaries.org/api
  The update reads the current gjDownloadURL, keeps provider metadata and attribution,
  and normalizes coastal labels. Follow the boundary-specific license. Boundaries
  are not official legal maps and may be outdated or inconsistent with the land mask.
- IMD RSMC New Delhi: https://rsmcnewdelhi.imd.gov.in/
  Consult current official advisories there. This package does not parse, scrape or
  automatically ingest IMD alerts. It provides a link and a manual structured
  forecast import template for official advisory positions.

Provider ZIP snapshots are stored as separate active.zip, archive.zip and
geometry.zip files, each committed only after validated acquisition and checksumming.
A single ZIP is atomically replaced; metadata includes retrieval UTC and member SHA256.
These checksums detect corruption, not publisher authentication. Provider network access
was not tested here. No real-time streaming or current cyclone data is bundled.
If provider availability or formats change, use the upload mode and consult official data.

## Scientific model
Track points retain UTC, recorded subbasin, nature, agency, WMO wind / pressure,
track type and source. The parser drops spur tracks and conflicting duplicate fixes.
It retains non-NI points to prevent connecting discontinuous NI track sections.
A track is classified by the first recorded NI fix's provider subbasin (AS/BB);
unknown remains unknown. This is not necessarily the true genesis basin.
Historical statistics count each observed track once by first NI fix year/month,
not by landfall; forecasts are excluded, synthetic demo statistics stay separate.
Winter Jan-Feb, pre-monsoon Mar-May, monsoon Jun-Sep, post-monsoon Oct-Dec are
calendar groups chosen for this project. The optional 34 kt peak filter is an
analysis threshold, not an IMD category; winds use different averaging periods
and may be missing. Counts include disturbances by default; incomplete archive
coverage and changing methods mean these counts are not official climatology.

For consecutive NI fixes with allowable time gap, the inherited V1.9A spherical
interpolation and sample/bisection finder detects water-to-land transitions.
A one-degree latitude index accelerates ring crossing tests; tests compare it
against the original polygon implementation. Each entry is checked for Indian
coastal state/UT containment using on-track points from the crossing to a
configurable 0–10 km inland probe distance. The default is 5 km.
One matching label => classified; multiple labels => ambiguous; no label =>
no coastal-state match. No nearest-state guess is used. The last category can
include foreign land, inland/lake entries, missing boundary data and mask
mismatch. The coastal group is a broad state-level grouping, not an actual
shoreline-orientation calculation; Tamil Nadu and Puducherry are treated
separately, and island territories are not assigned east/west mainland labels.
Geometric calculations may miss tiny islands or land crossings between samples.
A sampled entry may involve a lake or short gaps between islands rather than an
official mainland landfall. Source fix interval is not statistical confidence.
Crossing estimates and state classification are research outputs ONLY.

The seasonal statistics tab can calculate coastal crossings across up to 100
selected historical tracks. State counts distinguish event count and unique
tracks per state; a track can be counted in multiple states. Ambiguous and
unmatched events are excluded from classified counts and reported separately.

## Forecast import
The normalized CSV columns are in data/india_cyclone/demo/IMD_forecast_import_template.csv:
sid,name,basin,subbasin,time_utc,lat,lon,wind_kt,pressure_hpa,kind,source,issue_utc,uncertainty_km,nature,agency,track_type
For each official forecast point, preserve the real advisory reference in source,
set kind=forecast, BASIN NI, subbasin AS/BB if explicitly available,
and issue_utc / valid time_utc in ISO 8601 with UTC. Each distinct issue is a
separate forecast track; valid time must not precede issue. Nonforecast records
must leave issue_utc empty. Optional provider-reported uncertainty_km is
preserved but not converted into a new cone or probability model.
Uploaded content is not independently authenticated.

## Demonstration and Google Earth Pro
Demo data consists of three fictional engineering storm tracks and TWO artificial
rectangular masks with test state labels (not actual boundaries). Two events
are expected, one east and one west. Select Synthetic demonstration in Streamlit
without any provider data. In Google Earth Pro open demo-e.kmz / demo-w.kmz /
demo-o.kmz separately (date slider may need May/Oct 2020 or Nov 2021).
Each KML includes explicit synthetic naming and timestamped points; no storm data,
warning or event is real. For actual selected data download KML or KMZ from
the Streamlit track explorer. Not automatically refreshed once downloaded.

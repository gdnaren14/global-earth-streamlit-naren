# LIVE-V1.9A — Global cyclone landfall explorer
Additive patch for global-earth-streamlit-naren. Python 3.10+.

## Install on GitHub
Download and extract the ZIP. Upload the contents into the repository root,
preserving the directory paths. Do NOT upload the ZIP itself or put everything
in pages/. This patch does not replace any existing app.py, requirements.txt,
live_engine/__init__.py, data, or workflow. Back up your branch before uploading.
If the page number 155 is already occupied by an unrelated page, rename this
new page file to the next unused number; the module import stays unchanged.

| File / directory | Destination |
|---|---|
| pages/155_Global_Cyclone_Landfall.py | pages/ |
| live_engine/landfall_v19a/ | live_engine/landfall_v19a/ |
| scripts/update_landfall_v19a.py | scripts/ |
| data/cyclone_landfall/demo/ | data/cyclone_landfall/demo/ |
| .github/workflows/update_cyclone_landfall_v19a.yml | .github/workflows/ |
| tests/test_landfall_v19a.py | tests/ |
| google_earth/ | google_earth/ (or your local PC for Google Earth Pro) |
| docs/LIVE_V1_9A_README.md | docs/ |
| requirements-landfall-v19a.txt | reference; merge missing packages into root requirements.txt |

Existing automatic navigation should discover the page after deployment. If
your app uses a fixed st.navigation list, add st.Page("pages/155_Global_Cyclone_Landfall.py", title="Global Cyclone Landfall") to the existing cyclone group.
Do not replace the whole app. If you already have Streamlit and Plotly in your
requirements, verify compatibility rather than adding conflicting pins.

## First run
1. Open GitHub Actions and select **Update cyclone landfall V1.9A**.
2. Use Run workflow from the deployed/default branch. Check the job log.
   Scheduled workflow runs every six hours (GitHub schedules can be delayed).
   The workflow needs contents:write permission and a branch that permits bot pushes.
3. It validates the engine, retrieves data, validates CSV and GeoJSON,
   writes metadata with retrieval UTC, most recent fix UTC, and SHA-256, and
   publishes only data/cyclone_landfall/provider/. If downloading fails, no
   workflow commit is made; previously committed snapshots remain available.
   If GitHub Actions is disabled or branch protection blocks pushes, use a
   local clone and run the same command; commit data manually.
4. Open Streamlit, select Global Cyclone Landfall. Try Synthetic demonstration
   first; then Provider: recent-active or Provider: last 3 years.
5. Select basin and storm. Set sample step and max gap. Optional regional
   polygons can label entry points, e.g. state boundaries for India.
6. Download the estimated crossings CSV and KML for the selected track.

Local commands (from repository root):
```bash
python -m pip install -r requirements-landfall-v19a.txt
python -m unittest discover -s tests -p test_landfall_v19a.py -v
python -m scripts.update_landfall_v19a --archive both
streamlit run app.py
```
For standalone page testing use:
```bash
python -m streamlit run pages/155_Global_Cyclone_Landfall.py
```

## Sources / scope
- NOAA NCEI IBTrACS v04r01 (global best tracks, not an operational forecast):
  https://www.ncei.noaa.gov/products/international-best-track-archive
- Column definitions:
  https://www.ncei.noaa.gov/sites/default/files/2025-09/IBTrACS_v04r01_column_documentation.pdf
- Base URL: https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/
  Active file: ibtracs.ACTIVE.list.v04r01.csv (recent-active storms, not absence-of-hazard proof).
  Historical file: ibtracs.last3years.list.v04r01.csv.
- Natural Earth land polygons 1:50m:
  https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-land/
  https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson
- NOAA NHC regional official KML:
  https://www.nhc.noaa.gov/gis/activekml.php
- India official cyclone advisories: https://rsmcnewdelhi.imd.gov.in/

Provider downloads could not be tested in the development environment.
No provider login or secret is required for the configured public downloads;
providers may change access, service URLs and update rates.

## Scientific method
For each pair of consecutive UTC track fixes, skip gaps larger than the
chosen maximum and ambiguous antipodal paths. Interpolate positions on a
spherical great-circle path (radius 6371.0088 km), sample every chosen distance
(1–50 km), detect water-to-land transitions using a land polygon union with
holes, and refine the transition by bisection. Overlap with optional regional
polygons is checked at the first sampled point inside land.
Wind and pressure are linearly interpolated only if both reported endpoints
have valid values; missing values remain missing. WMO sustained wind averaging
intervals differ across agencies. Source timestamps are preserved, not treated
as an official landfall report. The reporting interval is a bracket on source
fixes, not a statistical confidence interval.

Limitations: sparse track points, curved true paths, narrow islands/features
between samples, imperfect land mask, boundary ambiguity and inland lakes can
influence events. It does not identify mainland vs island or distinguish inland
water for every case. Antimeridian geometries must be split at ±180 degrees;
the plot and KML break longitude-spanning lines. Uploaded state names and
boundaries are not included or independently verified. No new forecast model
or impact model is implemented. Numerical bisection precision does not imply
meteorological accuracy. No autonomous safety alerts or evacuation advice.
Regional forecasts are not globally aggregated.

## Uploaded forecast and rainfall
Use a normalized CSV with these exact field names:
```csv
sid,name,basin,time_utc,lat,lon,wind_kt,pressure_hpa,kind,source,issue_utc,uncertainty_km
```
Valid kind: observed, forecast, synthetic. Forecast tracks require issue_utc
and valid time >= issue. Track groups are separated by sid, kind and issue.
Use actual official forecast data, preserving source agency and issue UTC;
uploads are not authenticated by this app. The optional uncertainty_km field
is user/provider supplied. The crossing shows the larger endpoint value only
if both exist; it is not a newly calculated cone or landfall probability.
No fabricated forecasts are included. Duplicate/conflicting fixes are removed.
Dates use ISO-8601 UTC; missing timezone treated as UTC. Negative, missing and
non-finite intensity values are not supplied as zero. IBTrACS parser skips spurs.

Optional rainfall point CSV:
```csv
lat,lon,rain_mm,start_utc,end_utc,source
```
Points that overlap the track time interval are displayed. This is not a live
rainfall API, interpolated field, cyclone rainfall attribution, or storm-total
calculation. Do not upload confidential data. The demo uses artificial land
geometry and rainfall, and is not a real cyclone event.

## Google Earth Pro
Extract the Google Earth package anywhere on Windows; open the KMZ or KML using
File > Open. The synthetic track includes a visibly labeled synthetic crossing.
Open nhc_regional_official_network_link.kml to request the official regional
feed online (subject to NHC availability). This feed is not global. It is not
a replacement for official advisories. For a real selected track in Streamlit
download its KML; it is a static export.

# COASTAL-V1.0H — Coastal observations, tide gauges, altimetry and storm-surge validation research

This additive release continues COASTAL-V1.0G. It provides interactive CPU-rendered maps and charts, provider-derived dated data, reproducible acquisition and analysis, optional authenticated/user-supplied CSV import, downloadable CSV/KMZ files, and automatic navigation. No Cesium or WebGL is required. Research only: no operational hazard forecasts, inundation warnings or navigation decisions.

## Modules (12 new pages)

| ID | Page | Implemented analysis |
|---|---|---|
| CH061 | 461_Global_Tide_Gauge_Monitoring.py | Global PSMSL station catalogue, six current-window NOAA gauges |
| CH062 | 462_Indian_Coastal_Tide_Stations.py | 29 mainland/island catalogue records and historical monthly series; source links |
| CH063 | 463_Mangaluru_Coastal_Water_Level_Monitor.py | PSMSL Panambur (1423) RLR archive, local CSV import and IOC/INCOIS links |
| CH064 | 464_Astronomical_Tide_Prediction.py | NOAA station-local MSL astronomical predictions and day selector |
| CH065 | 465_Observed_Tidal_Residual_Analysis.py | Exact UTC matched observed-minus-astronomical tide, quality filter |
| CH066 | 466_Storm_Surge_Research_Estimation.py | Historical 2012 Hurricane Sandy residual and recent cases; theoretical inverse-barometer response |
| CH067 | 467_Satellite_Radar_Altimetry.py | Dated NOAA RADS mapped sea-level anomaly, global and regional |
| CH068 | 468_Coastal_Sea_Level_Rise.py | Complete calendar year RLR means and exploratory relative sea-level OLS |
| CH069 | 469_Extreme_Sea_Level_Statistics.py | Sample-window peak, empirical percentiles, threshold counts; not return levels |
| CH070 | 470_Coastal_Inundation_Research_Model.py | Hypothetical or authorized regular grid, four-neighbor connected water-level scenario (not geographic prediction) |
| CH071 | 471_Observation_and_Forecast_Comparison.py | Astronomical baseline, or issued local-datum forecast CSV; paired bias/MAE/RMSE |
| CH072 | 472_Integrated_Coastal_Observation_Dashboard.py | Data status, NOAA station map, independent refresh |

## GitHub and Streamlit

Use the upgrade patch for an existing checkout; cumulative ZIP includes the previous V1.0G release plus these pages. Extract into the repository root (not pages/ or data/). Back up current app.py first. The supplied app.py is an update of the recovered V1.0G package, not a fetched remote checkout; it groups IDs 370–472 under Coastline & Coastal Monitoring. Prior applications preserved byte-for-byte except root app.py (requirements identical). The complete package has 288 registered page scripts and 103 coastal scripts. Older optional root libraries may be missing from the supplied baseline; file discovery does not guarantee every prior application runtime works.

    global-earth-streamlit-naren/
      app.py
      requirements.txt
      requirements-coastal-v10h.txt
      live_engine/coastal_v10h/
      pages/461_*.py ... pages/472_*.py
      data/coastal_v10h/archive/
      data/coastal_v10h/*_template.csv
      google_earth/coastal_v10h/
      scripts/*coastal_v10h*.py
      tests/test_coastal_v10h.py
      docs/COASTAL_V1_0H_README.md
      .github/workflows/coastal_v10h_refresh.yml

Python 3.11 or 3.12 recommended. Local Windows, from the checkout root:

    py -3.11 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m streamlit run app.py

Independent H-only test and page:

    pip install -r requirements-coastal-v10h.txt
    python -m unittest discover -s tests -p "test_coastal_v10h.py"
    python -m streamlit run pages/472_Integrated_Coastal_Observation_Dashboard.py

GitHub repository https://github.com/gdnaren14/global-earth-streamlit-naren ; commit and push extracted paths, including hidden .github directory. Streamlit Community Cloud repository above, branch main, main file app.py. Reboot after dependencies change. Search home for Ocean / Tide Gauge / Mangaluru or select Coastline & Coastal Monitoring from sidebar. Do not overwrite unrelated custom changes without reviewing.

## Dynamic refresh

    python -m scripts.update_coastal_v10h
    python -m scripts.build_coastal_v10h_exports

Default NOAA query requests the current UTC calendar day and preceding two calendar days of observations, plus three further days of astronomical tides; the current day will be partial and provider timestamps lag. Six stations refreshed independently with up to 3 concurrent tasks. Validated NOAA altimetry is fetched from CoastWatch. Optional single provider: --provider tide_9414290 or --provider altimetry. Optional full historical PSMSL refresh: --provider psmsl. Rebuild fixed historical reference and PSMSL explicitly via python -m scripts.rebuild_coastal_v10h_reference.

The workflow .github/workflows/coastal_v10h_refresh.yml schedules 00:43, 06:43, 12:43, 18:43 UTC (06:13, 12:13, 18:13 IST and 00:13 next day). Run manually in GitHub Actions > Refresh coastal observations and tides > Run workflow. No secrets for included public providers; enable Actions and permitted contents-write access. Branch protection and concurrent workflows can prevent publication. If a push fails, rerun after other workflows finish. Upstream availability and GitHub schedules vary. Only valid data replace older snapshots; errors are logged and prior snapshots preserved. GitHub versioned cache persists across Streamlit restarts. The integrated page has an on-demand updater; Streamlit Cloud local disk is ephemeral, so on-demand refresh does not publish Git changes. No browser-side streaming.

## Data and interpretive limitations

- NOAA CO-OPS actual six-minute observations for San Francisco, The Battery (New York), Honolulu, Charleston, Key West and Seattle, 2026-12-22 through 2026-12-24 UTC: 4320 samples; 8640 astronomical predicted samples through 2026-12-27 UTC. NOAA requests use metric, gmt and station-local MSL. Each station has separate datum. Preserve preliminary/verified status and flags. Residual screening excludes unknown quality and tolerance flags; first six-minute number is outlier count, not a rejection flag. No interpolation or time shifting. Data may be revised.
- Historical verified hourly NOAA at The Battery, 2012-10-26–2012-11-02, 192 observation and 192 prediction records. Residual is NOT pure storm surge (wind, pressure, nonlinear tide interaction, other ocean dynamics, measurement/prediction error). Inverse-barometer response = (reference pressure − input pressure)/(rho g), a separate idealized equilibrium calculation; do not add to observed water levels or use as warning.
- PSMSL complete RLR catalogue 1,653 historical sites; all 29 Indian mainland/island catalogue locations and 12 selected non-India series with usable monthly values (41 total; 29,124 monthly values). Cape Town (1195) reference catalogue entry has no usable monthly records, not fabricated. Station 1423 Panambur: 462 valid monthly values May 1976–December 2024. RLR reference is arbitrary and station-local, not MSL or height above chart datum. Separate older Mangalore station 696 is not merged. Trends: arithmetic means of 12 monthly RLR values with flag 000, missing years remain absent; OLS only with >=10 complete years spanning >=10 years. No vertical land motion correction, uncertainty estimate, or attribution. Station attention flags and monthly missing-days information retained. Read station-specific documentation.
- IOC legacy unauthenticated Mangalore query returned empty array; no authorized v2 token or INCOIS authenticated live stream used. INCOIS / IOC / PSMSL links and authorized local CSV import are provided. No live Indian gauge numbers fabricated. Official sources: https://tsunami.incois.gov.in/TEWS/TGMap.jsp ; https://www.ioc-sealevelmonitoring.org/ssc/stationdetails.php?id=SSC-mang ; https://psmsl.org/data/obtaining/stations/1423.php .
- NOAA RADS satellite daily optimally interpolated SLA valid 2026-12-23; 2,227 global (~4° sampling) and 9,192 regional (~0.5° sampling) actual native-grid centers, overlapping grids. Altimeter data relative to product reference mean, not absolute station-local MSL, RLR or terrestrial elevation. No direct offshore validation or conversion. No Copernicus authenticated data used.
- Extreme stats are empirical within short windows, not return-period estimates. No probability or duration inference from sample count. Connected water-level model: user-selected static water level over hypothetical grid or user-supplied DEM with 4-neighbor ocean connectivity. No geographic inundation export, no tides/waves/wind/river flow/friction/time propagation. Not suitable for real safety decisions. The only synthetic output is the explicitly labeled non-geolocated educational terrain and CSV template example; other included measurements and model/prediction records are provider-derived.

## CSV imports

All templates in data/coastal_v10h/ (only DEM contains hypothetical examples). Local Mangaluru: time_utc,observed_m,predicted_m,datum,source. One documented datum and source and UTC Z timezone. Both input water levels must already share datum/units; user verification is necessary. Forecast comparison: station_id,datum,valid_utc,issue_utc,forecast_m. For NOAA station archive use exact datum string "NOAA station-local MSL", exact ID, UTC timestamps, issue <= valid, one forecast per valid instant. Import does not verify authenticity of timestamp/analysis. DEM: row,col,elevation_m,sea_seed (0/1) complete grid up to 200x200; blank elevation = blocked. All elevation and applied water level share user-specified datum. No absolute geographical coordinates. Uploads not persisted.

## Google Earth Pro

Extract independent package locally; open google_earth/coastal_v10h/coastal_observation_atlas.kml. Keep all 11 sibling KMZs; each contains doc.kml and opens independently. Original filenames must be preserved on GitHub; copy into exact google_earth/coastal_v10h/ directory. For automatic network access use coastal_observation_live_network.kml, referencing public main branch URLs; it refreshes layers every 6 hours after successful publication. No network access needed for offline atlas. Points are dated sampled station/altimeter layers; no live station measurements represented by catalogue-only locations. Separate local MS datum values must not be compared as elevations. No geographic KML for hypothetical grid.

See data/coastal_v10h/README_DATA.md for provider attributions; see COASTAL_V1_0H_Verification.txt for local regression and external acquisition results. No native Google Earth GUI, actual GitHub Actions run or user's Streamlit deployment test was performed.

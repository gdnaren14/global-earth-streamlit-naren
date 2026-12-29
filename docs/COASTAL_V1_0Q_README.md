# COASTAL-V1.0Q — Mountain Cryosphere and Indian Ocean Digital Twin
Upgrade from P, preserving existing applications. Fifteen pages CH169–CH183 (569–583); 214 coastal-program scripts total, 399 cumulative page scripts.

## Install in your GitHub repository
Repo: https://github.com/gdnaren14/global-earth-streamlit-naren/
1. Back up or branch your current repository before merging.
2. Extract the **upgrade patch**. Merge contents at repository root, not an extra COASTAL_V1_0Q directory. The cumulative ZIP is an alternative full baseline (contains previous supplied P release, not your unexamined GitHub-only edits).
3. Copy app.py to root; if you edited the deployed app independently, merge the navigation changes instead of overwriting. The home screen discovers nonempty syntactically valid scripts and unique URL paths; page files have to be uploaded.
4. Merge pages/569...583; live_engine/coastal_v10q/; data/coastal_v10q/ (including archive); google_earth/coastal_v10q/; scripts/update_coastal_v10q.py; tests/test_coastal_v10q.py; .github/workflows/update_coastal_v10q.yml; requirements-coastal-v10q.txt; docs. Do not put engine code in pages or data. Do not upload the ZIP itself.
5. Existing cumulative requirements.txt has numpy, pandas, Streamlit, Matplotlib, netCDF4 and pyshp required for rendering. Ensure your own root requirements.txt includes those libs. Install rasterio only on runner/local updater (in standalone requirements-coastal-v10q.txt); app reads prepared JSON and does not import rasterio at page startup.
6. Commit to main. Streamlit Community Cloud main file path: app.py. Use Python 3.11 if starting a new deployment. Repository app URL is the actual assigned .streamlit.app address (not the GitHub URL).
7. Open Home > Indian Ocean, Bay of Bengal & Arabian Sea, and Mountain Cryosphere & Snow Monitoring. New coastal groups are also visible via sidebar. Click 581, 582, 583 to see regional maps.

## Page IDs
569 Global Snow Cover Monitoring (SWE proxy); 570 Snow Water Equivalent Monitoring; 571 Global Permafrost Monitoring; 572 Himalayan Glacier Monitoring; 573 Karakoram Glacier Monitoring; 574 Tibetan Plateau Cryosphere (glacier estimates); 575 Glacial Lake Monitoring; 576 Glacial Lake Outburst Flood Screening (historical expansion, not hazard probability); 577 Snowmelt and River Runoff Analysis (conditional scenario); 578 Himalayan Glacier Mass Balance; 579 Indian Himalayan Cryosphere Dashboard; 580 Integrated Mountain Cryosphere Digital Twin; 581 Indian Ocean Climate Dashboard; 582 Bay of Bengal Climate Dashboard; 583 Arabian Sea Climate Dashboard.

## Dynamic updates (no account or API key required for these public providers)
Workflow: .github/workflows/update_coastal_v10q.yml. GitHub UI: https://github.com/gdnaren14/global-earth-streamlit-naren/actions
- Settings > Actions > General: allow actions and workflow write access as your organization/branch policy permits. Workflow explicitly requests contents:write; protected main may need a PR-based publishing arrangement.
- Actions > Update mountain snow and Indian Ocean > Run workflow > main.
- Daily target 04:35 UTC (10:05 IST), subject to Actions scheduling delays; latest successfully validated daily GFS snow and NOAA OISST/CRW joint ocean date are attempted independently. A failed provider retains archive; status JSON is published. Older seeds stay available. Out-of-order old dates are not promoted. Future dates rejected. Historical reanalysis, permafrost, WGMS and lake inventories are static research-release snapshots and need a new verified dataset/version when changed by providers, not daily fabricated updates.
- The refresh stores independently dated checksummed files in data/coastal_v10q/latest/, explicit refresh_status.json and newly generated KMZ under google_earth/coastal_v10q/. Repository grows with successful daily snapshots; move older snapshots into a separate archive/object store if needed.

Local update (run at repo root; Python 3.11 recommended):
```powershell
python -m pip install -r requirements-coastal-v10q.txt
python scripts/update_coastal_v10q.py
python -m unittest discover -s tests -p test_coastal_v10q.py
streamlit run app.py
```
GFS uses public S3 .idx byte ranges and Rasterio/GDAL GRIB driver. If a Range request fails, the previous validated GFS date is retained. NOAA OISST fallback tries final if preliminary historical file missing. Network and cloud deployment are not asserted to be tested merely because the provider snapshots work.

## Google Earth Pro
Extract the Google Earth ZIP (or the patch). Open google_earth/coastal_v10q/local_index.kml in Google Earth Pro, with KMZ files in the same folder. Expand network links and check layers of interest; all initially hidden for performance. No separate GIS install required. Individual KMZ uses offline embedded point icon; layer descriptions specify sample field and date.
For published files, use live_network.kml; raw GitHub URLs target main and refresh every hour in Google Earth Pro. Link refresh fetches newly committed snapshots; it is not streaming sensor data. A private repository raw URL may return 404/authorization. Use local mode or publish layers separately.
Direct GitHub location: https://github.com/gdnaren14/global-earth-streamlit-naren/tree/main/google_earth/coastal_v10q

## Scientific scope
Ocean dashboards use SST, SST anomaly, CRW daily category, standard duration and uncertainty; regional rectangles not official basin limits. NOAA provider dates and asset checksums available in provenance expander. Wind, currents, rainfall, waves, storms remain existing pages; Q does not implement new regional vector or forecast providers. No live glacier or permafrost observations. See data/coastal_v10q/README_DATA.md for citations, definitions, and coverage. GLOF screening is historical data exploration only, not warning or risk prediction. SWE decline does not uniquely represent melt; scenario assumes uniform input, no river routing.

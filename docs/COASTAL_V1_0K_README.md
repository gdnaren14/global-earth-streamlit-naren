# COASTAL-V1.0K — Coastal Pollution, Marine Plastics and Oil Spill Research Digital Twin
12 new applications CH097–CH108, pages 497–508. Built on COASTAL-V1.0J; cumulative navigation target 324 total page scripts, 139 coastal (IDs 370–508).

## Deployment
1. Extract the upgrade patch into your local global-earth-streamlit-naren root. Merge folders, replace root app.py. Do not nest inside COASTAL_V1_0K/. Do not upload ZIP as source code. The cumulative ZIP is a full previous release + K upgrade; merge with any personal changes instead of deleting your own files.
2. Place pages/497...508.py in root pages/, live_engine/coastal_v10k/ in live_engine/, data/coastal_v10k/ in data/, google_earth/coastal_v10k/ in google_earth/, scripts/, docs/, tests/, and .github/workflows/coastal_v10k_refresh.yml within root. Keep prior .github workflows. Root requirements.txt is inherited unchanged; new specific requirements are at root.
3. Use GitHub Desktop or local git, inspect git status, then git add app.py pages live_engine data google_earth scripts tests docs .github requirements-coastal-v10k.txt requirements-coastal-v10k-rebuild.txt; git commit -m "Add COASTAL-V1.0K marine pollution research"; git push origin main.
4. Streamlit Community Cloud: https://share.streamlit.io/ ; main branch app.py, Python 3.12 recommended. Existing root requirements have necessary Python packages. Reboot if required. Sidebar: Coastline & Coastal Monitoring. Home page links 497–508 near top of group. CPU maps avoid Cesium WebGL initialization.
5. Local: pip install -r requirements-coastal-v10k.txt; streamlit run app.py. Legacy pages may require additional dependencies in root requirements.txt. Unit tests: python -m unittest discover -s tests -p 'test_coastal_v10k.py'.

## Dynamic refresh
GitHub Actions: https://github.com/gdnaren14/global-earth-streamlit-naren/actions ; workflow **Refresh marine pollution research archives**.
- Sentinel-1 public catalogue: daily 03:17 UTC / 08:47 IST (rolling 24-day region).
- NOAA historic microplastics database: Mondays 03:47 UTC / 09:17 IST (paged full archive, maximum 100k).
- Manual Run workflow refreshes both sources. No new secret required for public metadata and archive access. GitHub scheduled runs can be delayed or disabled; Actions must be enabled; branch protection may block the built-in contents:write token. Nothing is actually pushed by this download.
- Local: python scripts/update_coastal_v10k.py; options --sar-only / --micro-only. Data source errors independently retain verified previous snapshot and publish attempt status; all requested source failures exit nonzero after status saved. Open data/coastal_v10k/latest/refresh_status.json or page 508. The initial verification refreshed both sources; NOAA sample dates unchanged, Copernicus latest scene 25 December 2026. Source changes may require updating schema.
- Interactive page 508 manual Copernicus refresh operates in the Streamlit server filesystem; its changes are not guaranteed persistent on Community Cloud. Page 508 shows dated records, not a live pollution field. User CSVs are session-only inputs (not committed by workflow).
- Static scientific releases (CWQI, published river estimates, OSPAR) are not silently refreshed or extrapolated.

## Google Earth Pro
Extract standalone Google Earth Pro package and open google_earth/coastal_v10k/doc.kml. Keep ten sibling KMZs. Separate point layers for observed archive and model estimates. Sentinel-1 polygons are scene footprints only. OSPAR is NE Atlantic data. Global river layer plots highest 2,000 estimates, regional subsets contain all points within rectangles.
For dynamic mode, after upload to public repo open google_earth/coastal_v10k/live_network_links.kml, whose links refer to exact GitHub raw paths and refresh every six hours. For a private repo links will not work without a separately authorized host. KML refresh does not itself run acquisition.
Offline regenerate: pip install -r requirements-coastal-v10k.txt; python scripts/build_coastal_v10k_kmz.py. Geo exports available directly from Streamlit for user supplied inputs and hypothetical drift path. State-level data is exported as CSV rather than fabricated geographical points. Google Earth Pro desktop was not executed in verification.

## Scientific note
Read data/coastal_v10k/README_DATA.md for all attribution, archive date caveats, bounds, absence of Karnataka samples, and licensing/quality notes. SAR scenes are not detections, low backscatter screen is not a classifier, drift is hypothetical, and discharge analysis requires independently authorized user measurements. Do not use this for emergency response, compliance determinations or water safety. 

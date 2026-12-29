# COASTAL-V1.0G — Ocean Dynamics and Coastal Water Levels Digital Twin

## Scope and pages

Additive upgrade from COASTAL-V1.0F. The cumulative source contains the earlier scientific applications and 12 new pages. All graphics use CPU-rendered maps and charts (no Cesium/WebGL requirement).

| ID | Page filename | Analysis |
|---|---|---|
| CH049 | 449_Global_Ocean_Current_Circulation.py | Sampled global altimetric geostrophic currents or marine model forecast |
| CH050 | 450_Arabian_Sea_Surface_Currents.py | Regional current vectors / hourly model timeline |
| CH051 | 451_Bay_of_Bengal_Surface_Currents.py | Regional current vectors / hourly model timeline |
| CH052 | 452_Somali_Current.py | Sampled western Indian Ocean current vectors |
| CH053 | 453_Indian_Ocean_Equatorial_Currents.py | Equatorial current components, not an equatorial geostrophic inference |
| CH054 | 454_Coastal_Upwelling.py | Historical coast/offshore SST contrast proxy |
| CH055 | 455_Ocean_Eddy_Candidates.py | Local SLA extrema screening; not tracked or confirmed eddies |
| CH056 | 456_Sea_Level_Anomalies.py | Sampled NOAA RADS sea-level anomaly field |
| CH057 | 457_Marine_Heatwaves.py | Daily NOAA category maps and consecutive positive-category screening |
| CH058 | 458_Ocean_Salinity_Analysis.py | WOA23 climatology, validated SMAP if available, authorized CSV import |
| CH059 | 459_Coastal_Extreme_Water_Levels.py | Finite forecast-window maximum and hourly threshold comparison |
| CH060 | 460_Integrated_Ocean_Dynamics_Dashboard.py | Data status, multiple analyses and explicit provider refresh |

## Install / merge

Extract the upgrade patch into the **root** of the existing repository (not inside data/ and not inside pages/). Preserve paths, including hidden .github. For a fresh checkout use the cumulative package. Back up the current app.py; the supplied root app.py is an updated auto-discovery navigator derived from the V1.0F package, not an edit of a remote checkout. It groups new pages under Coastline & Coastal Monitoring with unique numbered routes. It registers syntactically valid pages; individual runtimes can still require separate dependencies and data.

    global-earth-streamlit-naren/
      app.py
      requirements.txt
      requirements-coastal-v10g.txt
      live_engine/coastal_v10g/
      pages/449_*.py ... pages/460_*.py
      data/coastal_v10g/archive/
      data/coastal_v10g/salinity_template.csv
      google_earth/coastal_v10g/
      scripts/
      tests/test_coastal_v10g.py
      docs/COASTAL_V1_0G_README.md
      .github/workflows/coastal_v10g_refresh.yml

Local Windows (Python 3.11 or 3.12 recommended), from the root:

    py -3.11 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m streamlit run app.py

Isolated V1.0G development: install requirements-coastal-v10g.txt instead, then run:

    python -m unittest discover -s tests -p "test_coastal_v10g.py"
    python -m streamlit run pages/460_Integrated_Ocean_Dynamics_Dashboard.py

GitHub: https://github.com/gdnaren14/global-earth-streamlit-naren/tree/main
Upload/commit extracted paths. For a local clone, use git status, git add the changed files, git commit, git push. On Streamlit Community Cloud set repository above, branch main, main file path app.py. Select Python 3.11 or 3.12 where available. Reboot after dependencies change. Select a new page in the coastal/hydrology group or search the home catalog.

## Dynamic data / static references

From repository root:

    python -m scripts.update_coastal_v10g
    python -m scripts.build_coastal_v10g_exports

To refresh only one provider, append --provider currents (or coastal, sla, mhw, salinity). The updater records individual successes and failures and retains last validated snapshots. A partial success does not imply all datasets refreshed. The new pages use validated latest data where available, otherwise the archive; the integrated page exposes an on-demand refresh and provenance. Freshness is determined by the provider-valid time, not the time the user opens the page. Community Cloud disk is ephemeral; Git publication provides persistence. The workflow at .github/workflows/coastal_v10g_refresh.yml runs at 00:37, 06:37, 12:37 and 18:37 UTC (schedule may be delayed) or manually in Actions > Refresh coastal ocean dynamics > Run workflow. It fetches, validates, exports and attempts to commit data/latest and KMZ updates; repository Actions and permitted contents-write access are required. No secret required by the included public providers. Respect terms and rate limits. A protected branch or disabled Actions may prevent publishing. Workflow not run on user's repository here.

Optional reference re-download:

    python -m scripts.rebuild_coastal_v10g_reference

WOA and the two OISST dates are fixed historical references, not all-time archives. Do not overwrite their temporal labels with today's date.

## Data sources and interpretation

| Source | Included archive | Scientific interpretation |
|---|---|---|
| [Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api) | 111 candidate locations × 72 hours, Dec 24–26 2026 UTC; 7 offshore locations × 120 hours Dec 24–28 | Model forecasts, sampled points, current direction TOWARD; combined ocean-current product, not measured drifters. Sea level relative to global MSL, not a port chart datum. |
| [NOAA CoastWatch RADS SLA](https://coastwatch.noaa.gov/data/pub0015/coastwatch/rads/sla/) | Dec 23 2026; 2227 global + 9192 regional samples | SLA and absolute geostrophic components; sampled not full-resolution maps. Equatorial ageostrophic processes are not represented by geostrophic current. |
| [NOAA Coral Reef Watch MHW](https://coralreefwatch.noaa.gov/product/marine_heatwave/) | Dec 15–21 2026 daily categories, 30348 sample-days | Source category plus separate five-day positive-category screening. Not a validated full event duration/catalogue. Gaps cannot establish continuous conditions. |
| [NOAA World Ocean Atlas 2023](https://www.ncei.noaa.gov/products/world-ocean-atlas) | December 1991–2020 normal; returned depth 1.25 m; 8306 sampled rows | Practical salinity climatology, not current conditions. Latitude subset approx. 60°S–60°N. |
| [NOAA CoastWatch SMAP](https://www.star.nesdis.noaa.gov/socd/ow/coastwatch/smap.php) | No valid live archive | Source decoded date inconsistent with requested day and was rejected; no fabricated fields. Authorized CSV is an alternative. |
| [NOAA OISST v2.1](https://www.ncei.noaa.gov/products/optimum-interpolation-sst) | July 15 and Dec 15 2025; 5 pairs on each date | Coast/offshore temperature contrast; does not establish upwelling or causality. |

Source attribution: NOAA/NESDIS, NOAA/NCEI, NOAA Coral Reef Watch; Open-Meteo and contributing marine model providers, see linked product documentation and individual metadata; Natural Earth public-domain cartography. Global and regional sampling overlaps; counts are not independent and do not represent ocean area. Missing values remain absent. The included outputs are research and visualization tools, not official navigation, cyclone, flood, surge or other safety alerts. For operational decisions use official agencies and locally validated information. No Copernicus Marine account was used; live Copernicus access is not included in this release.

## Google Earth Pro

Extract the independent Google Earth Pro ZIP anywhere locally. Open google_earth/coastal_v10g/ocean_dynamics_atlas.kml with Google Earth Pro. Keep all 13 .kmz files beside that KML. Each KMZ also opens independently and has its own embedded doc.kml. These are dated snapshots; selecting a network link does not fetch provider data unless the GitHub publisher has produced new snapshots.

For online updates, upload the contents at the exact repository path google_earth/coastal_v10g/ and open ocean_dynamics_live_network.kml in Google Earth Pro. Its URLs refer to the public main branch of gdnaren14/global-earth-streamlit-naren. If private or hosted elsewhere, update URLs and use a supported public access location. Only refreshed layers are updated; fixed climate/historical layers stay fixed. Keep filenames unchanged from ZIP. The standalone KMZ copies are convenient for local viewing only.

## Verification and remaining limits

See COASTAL_V1_0G_Verification.txt. Native Google Earth Pro and the user's actual Streamlit Cloud deployment have not been exercised here. Maps use point/vector samples and descriptive summaries, not validated high-resolution forecasts or alerts.

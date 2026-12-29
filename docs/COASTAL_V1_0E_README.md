# COASTAL-V1.0E — Integrated Monsoon, Extreme Rainfall, Flood and Cyclone Monitoring
Extends V1.0D. Research only: no operational flood, cyclone, storm surge, monsoon-onset or dam-control prediction. Provider forecasts are unvalidated within this project. Local generic simulations are mass-balanced reference exercises only.

## Installation
Download and extract the upgrade patch, copy its contents into the existing global-earth-streamlit-naren repo without extra wrapper folder. Back up your app.py; replace with new file. Merge requirements.txt (netCDF4 dependency added), retaining your existing custom dependencies. Keep requirements-coastal-v10e.txt in root for the standalone exports or refresh workflow. Copy pages/425_*.py–436_*.py into pages; live_engine/coastal_v10e/ into matching directory; data/coastal_v10e/ (archive, latest, templates), google_earth/coastal_v10e/, scripts/, tests/, docs/ and .github/workflows/coastal_v10e_refresh.yml to matching paths. Do not upload ZIP itself. Preserve previous pages and modules. Cumulative Streamlit ZIP derives from released V1.0D archive (not a fresh clone of user's remote GitHub). All 252 scripts detected; 67 coastal (370–436), retained older navigation groups. If Streamlit Cloud does not show changes, commit to main and reboot. Main file is app.py; Python 3.12 recommended.

Local Windows:
```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Select Coastline & Coastal Monitoring. The CPU charts do not require Cesium/WebGL.

## Modules
| CH | Page | Description |
|---|---|---|
|025|425|Global monsoon monitoring: monthly/annual calendar precipitation sums at 16 selected points; saved 2025 or fetch year |
|026|426|India: six sample sites, June–September and October–December totals; monthly chart; not actual spatial monsoon extent |
|027|427|Western Ghats: model point transect, precipitation and provider elevation metadata |
|028|428|Approximate partial 500–850 hPa moisture transport, selected UTC model hour, vectors and point chart |
|029|429|Direct GFS total-column water vapour, separate partial layer water estimate; time-series and map |
|030|430|Daily empirical quantiles and rolling complete-window totals, consecutive descriptive threshold runs; archive or fetch |
|031|431|Authorized IMD daily normalized CSV or NetCDF slice; metadata inventory, units check, missing mask, CSV/KMZ |
|032|432|Generic constant-loss and linear-store runoff accounting, illustrative/uploaded/model-point rainfall |
|033|433|Urban area-equivalent retention/drainage/overflow budget; not street flood-depth |
|034|434|Historical FENGAL best-track sample and ERA5 day/radius association; not attributable cyclone-only rainfall |
|035|435|Paired coastal precipitation and offshore MSL-relative sea-level model hours; descriptive joint thresholds, no coupling |
|036|436|Dataset source status, counts, valid windows, refresh status and module list |

## Scientific methods and limits
Monthly and seasonal totals require every calendar day in the chosen period to be available (partial totals and coverage tracked separately; incomplete totals blank). Current-year requests stop at least seven days before UTC today to respect historical model latency. Calendar periods are not universal monsoon season definitions. Empirical sample quantiles are not return periods. Missing days interrupt threshold runs and rolling windows. ERA5 precipitation includes snowfall water equivalent where present.

Moisture reference: saturation vapour pressure over liquid water e_s≈6.112 exp[17.67 T/(243.5+T)] hPa; e=e_s RH/100; q=0.622 e/(p−0.378 e). East and north winds are -speed*sin(direction) and -speed*cos(direction), where direction is meteorological FROM. Below-surface pressure levels masked using model surface pressure. Trapezoid integration of q*u and q*v over 500–850 hPa / standard gravity gives partial integrated transport in kg m^-1 s^-1; q integration yields partial column kg/m². Only three discrete levels, saturation approximation and no extrapolation above/below them. Direct provider total-column integrated water vapour is distinct. Sparse points/arrows do not represent a continuous field, and arrows use a display scale, not physical displacement.

Scenario runoff per hourly interval P: effective rain=max(0,P-constant_loss); volume store receives effective mm; outflow=available*(1-exp(-1/tau)); storage is residual, discharge reference=outflow_mm*area_km²*1000/3600. No calibration, storm travel time, terrain coupling or actual flood prediction. Urban effective rainfall = rainfall minus pervious fraction times min(rainfall,loss); remove up to drain capacity, overflow above hypothetical area-equivalent storage cap. All depths are over the assumed whole area, not local ponding depth. Initial storage zero, conservation tested; no actual drainage-network hydraulics.

FENGAL track distance is minimum great-circle distance among archived track samples on each matching UTC calendar day, not continuous closest approach or cyclone influence radius. Daily precipitation may have many unrelated causes. Compound example aligns exact UTC model timestamps for coastal and offshore grid samples; joint threshold counts only hours with both rainfall and MSL-relative sea-level values. Wave height separate, no adding unrelated units, joint probability or flood hazard interpretation.

## IMD integration
Visit https://www.imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html and access the permitted daily rainfall file under the provider's terms. The release includes no real IMD file. Page 431 accepts:
- CSV <=12 MB, maximum 100,000 distinct WGS84 cell centers with columns latitude,longitude,rain_mm; one product date label at a time; blank unknown.
- NetCDF <=100 MB, max 100k sampled cells; inspect variable inventory, select exactly three dimensional rainfall (time, lat, lon in arbitrary order), 1-D coordinate variables with explicit degrees_north/degrees_east, rainfall mm, Gregorian/standard calendar. Select date index and spatial stride. Fill/masked cells remain NaN; scale/offset decoded by netCDF4. Provider UTC or accumulation convention must be supplied in provenance, since date label alone does not establish a daily window. Tested using synthetic NetCDF with masked values and permuted dimension order, not actual IMD file. Native binary GRD, curvilinear grids and nonstandard calendars not supported.
- Google Earth point KMZ intentionally downsampled to <=2000 exported cells; CSV retains full selected slice. No fabricated IMD observation when source unavailable. Provider account/permission requirements must be satisfied outside the app.

## Dynamic updates
The new workflow path: .github/workflows/coastal_v10e_refresh.yml
GitHub Actions -> Refresh coastal monsoon and moisture models -> Run workflow, main branch. Schedule every six hours (UTC minute 17), best-effort with public model access. It updates three model snapshots under data/coastal_v10e/latest/, plus status and checksum manifest. This does not update official warnings or download IMD measurements. Repository Actions write permission and branch policy must permit commit/push. On failures previous successful file preserved; page shows source and exact validity window, not real-time telemetry.

Local refresh:
```powershell
python scripts/update_coastal_v10e.py
```
Fetch full bundled historical windows plus model snapshots:
```powershell
python scripts/update_coastal_v10e.py --archive
```
Archive months/years can also be selected in the global/India and extreme precipitation pages. Prior coastal metadata, GloFAS, marine and seismic workflows remain unchanged. Follow upstream quotas and terms before any commercial use.

## Google Earth Pro standalone package
Extract locally and open google_earth/coastal_v10e/coastal_monsoon_atlas.kml. It references nine sibling KMZ files: global and India sample precipitation totals, Western Ghats transect, partial moisture vectors, TCWV, FENGAL historical track and period precipitation, timed coastal rain and offshore sea level. Open individual KMZs directly if preferred. It is a local archive atlas, not continuously streamed overlays. Rebuild after refreshing data:
```powershell
python -m pip install -r requirements-coastal-v10e.txt
python scripts/update_coastal_v10e.py
python scripts/build_coastal_v10e_exports.py
```
Export user-authorized IMD CSV:
```powershell
python scripts/export_coastal_v10e.py my_grid.csv my_grid.kmz --source "Product/version, date, accumulation convention, permitted source" --date-label 2025-07-01
```
For NetCDF specify --var and actual --lat, --lon, --time variable names and --index/--stride. The exported points include date and source notes. No authentic data invented by the example template.

## Verification
At root run:
```powershell
python -m unittest discover -s tests -p "test_*.py"
python tests/smoke_streamlit_coastal_v10e.py
python tests/smoke_coastal_v10e_interactions.py
```
See measured verification text. Local tests do not exercise native Google Earth, Streamlit Cloud deployment, real IMD authentication or scientific forecast skill. See data/coastal_v10e/README_DATA.md for provider citations and provenance.

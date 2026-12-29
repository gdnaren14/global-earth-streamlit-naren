# COASTAL-V1.0N — Ocean Biogeochemistry and Marine Carbon Cycle Digital Twin

Additive upgrade to COASTAL-V1.0M: CH133–CH144, pages 533–544. Prepared 25 December 2026. The cumulative source combines the previous M release and these additions (360 registered pages, 175 coastal pages); it does not represent a verified deployment to your GitHub repository.

## 1. Installation (existing repository)
1. Download the upgrade patch, not the cumulative ZIP, if older pages are already installed.
2. Extract on Windows using "Extract All"; copy the **contents** (not the outer ZIP/folder) into the root of your local clone of `global-earth-streamlit-naren`. Merge folders; preserve existing older files.
3. Use the included `app.py` at repository root only after backing up your customized app.py. Auto-discovery registers nonempty valid page scripts with unique routes, including 533–544.
4. Merge the requirements from `requirements-coastal-v10n.txt` into the existing root requirements.txt; do not discard previous dependencies. The cumulative root requirements already contain equivalent packages. Python 3.11 is recommended.
5. Upload page scripts to pages/, Python engines to live_engine/coastal_v10n/, archives to data/coastal_v10n/archive/, KMZ/KML to google_earth/coastal_v10n/, scripts to scripts/, and workflow to .github/workflows/.
6. Commit and push to main. On Streamlit Cloud, point the main file to app.py, then reboot from Manage app if necessary. In sidebar find Coastline & Coastal Monitoring. Home displays registered pages and quick links.
7. For a new local deployment, extract cumulative ZIP, install root requirements.txt, and run `streamlit run app.py`.

GitHub: https://github.com/gdnaren14/global-earth-streamlit-naren  
Pages directory: https://github.com/gdnaren14/global-earth-streamlit-naren/tree/main/pages  
Actions: https://github.com/gdnaren14/global-earth-streamlit-naren/actions

## 2. Paths and modules

| ID | Page filename | Capability |
|---|---|---|
| CH133 | 533_Global_Ocean_Biogeochemistry_Monitor.py | Dropdown of seven fields, regional/depth selection where available |
| CH134 | 534_Ocean_Acidification_Monitor.py | Station pH daily series, last-observation map, H+ activity ratio scenario |
| CH135 | 535_Ocean_pH_Distribution.py | GLODAP standardized surface pH, total scale 25 °C and 0 dbar |
| CH136 | 536_Ocean_Carbon_Dioxide_Monitor.py | Station pCO2 vs independent historical DIC map |
| CH137 | 537_Air_Sea_Carbon_Exchange.py | Paired water-air pCO2 and coefficient-based flux scenario |
| CH138 | 538_Marine_Carbon_Cycle_Simulation.py | Four-box conservative educational model |
| CH139 | 539_Ocean_Alkalinity_Monitor.py | GLODAP total alkalinity |
| CH140 | 540_Ocean_Nitrate_Distribution.py | WOA23 0, 50, 100, 200, 500, 1000 m |
| CH141 | 541_Ocean_Phosphate_Distribution.py | WOA23 identical depth choice |
| CH142 | 542_Ocean_Silicate_Distribution.py | WOA23 identical depth choice |
| CH143 | 543_Arabian_Sea_Oxygen_Minimum_Zone.py | Arabian Sea window 45–80°E / 0–30°N; native 1° grid; transect/profile 0–1500 m |
| CH144 | 544_Integrated_Marine_Biogeochemistry_Digital_Twin.py | Source status, manual refresh, interactive explorer, KML network download |

Engine: `live_engine/coastal_v10n/providers.py` (bounded HTTPS fetches, schema, dates, units, masks, atomic checksummed snapshots and no timestamp rollback); `analysis.py` (profiles, daily means, ratio and flux, mass conservation); `ui.py` (CPU visualization); `exports.py` (KML/KMZ).

## 3. Data sources and interpretation

* WOA23, Reagan et al. (2024), NOAA NCEI Accession 0270533, https://www.ncei.noaa.gov/access/world-ocean-atlas-2023/ . Annual historical analyzed fields 1965–2022. Native WOA 1° grid; web global maps sample every second axis cell without averaging, native 1° regional subset. Six global levels for all WOA parameters, regional oxygen at native standard levels through 1500 m. Units µmol/kg. Masked cells are absent—not zero. Cell-count statistics are not area-weighted ocean means.
* GLODAPv2.2016b, Lauvset et al. (2016), *A new global interior ocean mapped climatology: the 1°x1° GLODAP version 2*, doi:10.5194/essd-8-325-2016. Original product https://glodap.info/index.php/mapped-data-product/ ; surface subset via EMODnet Physics https://erddap.emodnet-physics.eu/erddap/info/GLODAPv2_2016b_MappedClimatologies/index.html . Provider gap-filled maps use 1972–2013 inputs; pH and DIC normalized to 2002, TA 1972–2013. Only surface index 0; no unsupported physical depth conversion. pH on total scale at standardized 25°C, 0 dbar, not in-situ pH; DIC and alkalinity µmol/kg. The provider masks particular marginal seas and notes limits at very high latitude. Do not compare this map directly with buoy pH to infer an acidification trend.
* NOAA PMEL Carbon Program, Sutton et al. (2019), *Autonomous seawater pCO2 and pH time series from 40 surface buoys and the emergence of anthropogenic trends*, doi:10.5194/essd-11-421-2019, https://data.pmel.noaa.gov/pmel/erddap/info/all_pmel_co2_moorings/index.html . 25,733 chemistry-containing validated rows from 13 stations; 2024-01-01T00:17:00Z to 2025-08-21T18:17:00Z. 6,142 completely chemistry-empty rows excluded and 68 conflicting station-time-location keys excluded. Exact duplicates are collapsed; missing values are retained as null. No extrapolation to uninstrumented ocean. Latest station data differ in observation date; no implied simultaneous global field. pH as reported by provider; consult station instrument metadata before comparisons. Daily averages are means of available records, with record counts, not equal-duration ocean averages; missing days blank.
* Natural Earth simplified coastline context, public-domain map data, https://www.naturalearthdata.com/ . Context coastline is not a local survey or navigation product.

All source URLs and raw response SHA256s are in checksummed JSON snapshots; dates are source periods or observation timestamps, distinct from retrieval time. Nothing in this release is an operational ocean warning, navigation, human health or climate prediction system.

## 4. Static and dynamic processing
* Bundled archives work offline. Monthly/yearly historical fields are not live weather. Explicit manual `python scripts/update_coastal_v10n.py --rebuild-climatologies` reacquires fixed scientific products (large downloads). It does not update to a new scientific edition automatically.
* `python scripts/update_coastal_v10n.py --export-only` rebuilds overlays from latest validated data or bundled archive.
* `python scripts/update_coastal_v10n.py` queries NOAA PMEL for records on/after 2024-01-01; validates, atomically writes data/coastal_v10n/latest/mooring.json, regenerates KMZ/KML. A failed query leaves an earlier archive available. Limit 20 MB per observation request; if exceeded, change to a documented bounded time window or add paging in a future release. Scheduled GitHub workflow runs weekly Monday 03:35 UTC (09:05 IST), and supports manual workflow_dispatch. The HTTP request was executed during development and returned the same 2025-08-21 provider endpoint. No live data claim; provider freshness governs.
* GitHub Actions: Settings → Actions → General → Workflow permissions → Read and write (or repository policy permitting write), then Actions → Update marine biogeochemistry observations → Run workflow. The workflow uses explicit contents: write and commits only validated snapshots and overlays. If branch protection blocks push, review and use a pull-request publication approach.
* Streamlit manual refresh writes its local workspace; it does not publish to GitHub. Use Actions to publish overlays for network links.

## 5. Google Earth Pro
1. Extract Google Earth Pro ZIP. Open google_earth/coastal_v10n/local_index.kml and enable one layer at a time, or open individual KMZ. Files must remain together for relative links. Surface maps are sampled points at 0 m; arabian_oxygen.kmz is 200 m. Only 11 KMZ, not every selectable depth in Streamlit. Point symbols are color-binned; click to read exact value and provenance.
2. Upload all google_earth/coastal_v10n/* to GitHub main. Open live_network.kml for URL links refreshing once per hour. Live network URL is configured for the named user repository; if using another repository or branch, edit URLs in exports.py and regenerate. Files need public raw-URL access.
3. KMZ generation uses Python + NumPy/Pandas/NetCDF4 rather than Google Earth API, no Cesium token or WebGL requirement for Streamlit rendering. Google Earth Pro desktop rendering not executed in the test environment.

## 6. Scientific calculations
pH change: activity ratio = 10^(initial pH - final pH) on same pH scale. A 0.1 drop corresponds to 1.2589 (25.89% increased H+ activity). Educational calculation only.
Gas exchange: F = k K0 (pCO2water − pCO2air) × 0.001 mmol/m²/day, k in m/day, K0 in mol/m³/atm, pressure in µatm. Positive sea-to-air, negative ocean uptake. Pair only same raw record; k and K0 are user scenarios, not measured coefficients; no claim of actual global flux.
Carbon cycle: transfer fractions between atmosphere, surface ocean, deep ocean, sediment; conservative arbitrary stocks and discrete steps. Not a calibrated Earth carbon inventory or forecast.
Oxygen maps: user-selected threshold, count valid sample cells below threshold, no automatic identification of ecological hypoxia risk. Profiles at nearest native grid cell, not vertical interpolation or exact local measurements.

## 7. Verification
Run `python -m unittest discover -s tests -p test_coastal_v10n.py`; UI smoke script using cumulative package from root: `python scripts/test_coastal_v10n_ui.py`. See COASTAL_V1_0N_Verification.txt for executed results and limits.

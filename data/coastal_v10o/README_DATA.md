# Data provenance — COASTAL-V1.0O

- NOAA Coral Reef Watch daily global marine heatwave product: https://coralreefwatch.noaa.gov/product/marine_heatwave/
  Native 0.05 degree grids; daily category, event duration and uncertainty fields.
  Category is provider encoded 0–5, not a temperature difference. Duration is retained exactly. 1–4 day durations are candidate events, not established events; provider uncertainty takes precedence.
- NOAA OISST: https://www.ncei.noaa.gov/products/optimum-interpolation-sst
  Native 0.25 degree daily SST and 1971–2000 climatology anomaly in degrees Celsius. Preliminary values may be revised. Sea ice and marginal ice SST estimates require caution.
- NOAA CPC ONI: https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v6.php
  Current operational ENSO index and discussion: https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/
  ONI and RONI from ERSSTv6, January 1950–October 2026 center months as downloaded; 922 seasons each.
- NOAA PSL DMI: https://psl.noaa.gov/gcos_wgsp/Timeseries/DMI/
  HadISST1.1 monthly data Jan 1870–July 2026, 1879 values, missing sentinel filtered.
- NASA POWER: https://power.larc.nasa.gov/docs/services/api/temporal/monthly/
  Jan 1981–Dec 2025, 540 months, four point locations (21N/77E,21N/83E,25N/77E,25N/83E). PRECTOTCORR, MERRA-2 derived estimates. Equal sample mean; not official all-India rainfall or area-weighted statistics.

Daily archives: 20261217 through 20261223 inclusive, paired CRW and OISST; global 2-degree sample; regional native OISST quarter-degree sample with nearest CRW lookup. Missing values kept as null. Exact source URLs, acquisition timestamps, metadata and integrity checks are stored with datasets. All products have independent valid times. The rainfall substitute was selected because a direct GPCP download timed out.

# COASTAL-V1.0L data inventory
All stored scientific snapshots are compact JSON with a canonical payload SHA-256.
Provider URLs, acquisition time and raw response hash are included where a raw response was obtained.
Transcribed official tables identify their publication URLs and are explicitly transcriptions. The raw WOA (72 MB), World Bank responses and PDF are not bundled; reproducible acquisition is described below.
 
| Dataset | Valid period | Classification |
|---|---|---|
| capture.json | 1960–2024 (country-dependent) | FAO via World Bank; annual capture both inland and marine, metric tonnes |
| aquaculture.json | 1960–2024 (country-dependent) | FAO via World Bank; annual aquaculture both inland and marine, metric tonnes |
| fao_marine.json | 2022 | Published FAO SOFIA 2024 global marine 81.0 and inland 11.3 million tonnes |
| cmfri.json | 2023–2024 | ICAR-CMFRI mainland state table, calendar year; published total retained even when state rounding differs |
| cmfri_headlines.json | 2024–2025 | Published rounded national totals including A&N coverage; Karnataka 2025 rounded state headline separate |
| sst.json | 2026-12-22 | NOAA NCEI OISST v2.1 preliminary daily analyzed SST, not station temperature or raw imagery |
| chl_global.json; chl_karnataka.json | 2026-12-22 | NOAA-20 VIIRS Level-3 chlorophyll retrieval (unfilled gaps); inherited verified V1.0J snapshots |
| oxygen.json | 1965–2022 annual climatology | NOAA WOA23 objectively analyzed oxygen, six standard depths; not live oxygen |

World Bank source (FAO, CC BY 4.0): https://data.worldbank.org/indicator/ER.FSH.CAPT.MT and https://data.worldbank.org/indicator/ER.FSH.AQUA.MT. 
World Bank capital coordinates are only national/territory statistical display anchors. Missing records remain absent; no country aggregates are added to WLD. Annual releases are not telemetry.
FAO SOFIA headline: https://www.fao.org/newsroom/detail/fao-report-global-fisheries-and-aquaculture-production-reaches-a-new-record-high/en
CMFRI: https://www.cmfri.org.in/state2023 ; https://www.cmfri.org.in/state2024 ; https://eprints.cmfri.org.in/19715/
CMFRI table anchors are indicative coastal towns. No geospatial fishing-ground or district-level measurement inferred. Exact 2023 row sum 3,530,492 t vs published 3,530,491 t; keep the source totals.
OISST: https://www.ncei.noaa.gov/products/optimum-interpolation-sst ; sample at native 0.25° for Karnataka-region, 0.5° India region and 2° global. Missing land cells omitted.
NOAA CoastWatch: https://coastwatch.noaa.gov/ ; retrieval from NOAA-20 daily griddap; sample spacing ~3° global, 0.075° regional. Source time is retained; cloud/invalid cells not interpolated.
WOA: https://www.ncei.noaa.gov/access/world-ocean-atlas-2023/ ; variable o_an, annual all-time-period 1965–2022 1° source, 2° stride global, native regional. Depths 0/50/100/200/500/1000 m. No temporal matching to daily SST; fixed-density optional mg/L conversion is approximate.
Natural Earth 50m coastline public domain: https://www.naturalearthdata.com/ ; simplified coastline for context, not administrative or marine jurisdiction boundaries.
 
## Refresh
Daily OISST and chlorophyll and weekly World Bank annual release check. CMFRI/FAO and WOA remain dated publication archives, not automatically relabeled "live". Provider failures retain validated older snapshots. `data/coastal_v10l/latest/` contains only locally or workflow acquired snapshots and refresh status. Source files may change on a provider revision.

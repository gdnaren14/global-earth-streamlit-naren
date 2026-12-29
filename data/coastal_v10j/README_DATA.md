# COASTAL-V1.0J data inventory

Provider-derived archives prepared 2026-12-25. Source dates, URLs, raw response SHA-256 (when available), and canonical payload checksums are embedded. 'Latest' means the most recently validated local snapshot, not necessarily today's condition. No synthetic scientific observations are bundled.

| Data | Product and coverage | Date |
|---|---|---|
| gmw_history | GMW v3.0, global + 122 countries/territories, 11 mapped epochs, 1353 rows | 1996–2020 |
| gmw_v4 | GMW v4.0.19, global + 128 countries/territories | 2020 |
| gmw_tiles | GMW v3.0 tile footprints, 1521 polygons, coverage only | v3 |
| gmw_pair | Same-grid crop of GMW tile N13E074, 855 × 855, near Mangaluru | 1996/2020 |
| fsi_states | ISFR 2023 Table 3.3, 12 coastal states/UTs | revised 2021/2023 |
| fsi_karnataka | ISFR 2023 Table 3.4, three districts | revised 2021/2023 |
| reef_stations | NOAA CRW 214 regional virtual stations | 2026-12-23 |
| reef_lakshadweep and reef_maldives | Daily regional heat-stress series | 1985-03-31 to 2026-12-23 |
| chlorophyll, kd490, spm | Archived NOAA MSL12 9 km three-sensor DINEOF gap-filled daily analysis; sampled grids (regional subset) | 2026-11-05 12 UTC |
| chlorophyll_history | 8 sampled historical local epochs for exploratory anomaly screening | 2026-10-15–11-05 |
| chl_recent | NOAA-20 VIIRS L3 daily chlorophyll, native approx. 0.0375 degree spacing, sampled, missing/cloud/land omitted | 2026-12-22 12 UTC |
| natural_earth_coastlines | Natural Earth reference coastline, 1:50m | reference |
| sensor_template.csv | User-supplied measurement import header only | no measurements |

## Sources and limitations
- GMW v3: https://zenodo.org/records/6894273 (CC BY 4.0), original workbooks and source metadata in source_metadata/. Ten original confidence intervals do not bracket the corresponding estimates; those rows are flagged, not corrected. V4 revised methodology is independent; no direct subtraction against v3.
- GMW crop bounds approx. 74.75–74.94 E, 12.80–12.99 N. The class-1 mask contains 895 of 731025 pixels in each epoch; all 895 coincide. Zero/nodata is unmapped, not a confirmed habitat absence. Approximate authalic-sphere mapped class area ~0.533 km²; not a regional inventory or proof of unchanged habitat.
- FSI: https://fsi.nic.in/uploads/isfr2023/isfr_book_eng-vol-1_2023.pdf, tables 3.3, 3.4. Factual numerical transcription; not invented district polygons.
- NOAA Coral Reef Watch: https://coralreefwatch.noaa.gov/product/vs/data.php; regional markers workbook and station summaries. Virtual-station markers are NOT the entire reef footprint or field measurements of bleaching. Lakshadweep and Maldives are regional summaries using a hotspot percentile methodology.
- NOAA CoastWatch: https://coastwatch.noaa.gov/erddap; old archive products noaacwNPPN20S3ASCIDINEOFDaily, noaacwNPPN20S3AkdSCIDINEOFDaily, noaacwNPPN20S3AspmSCIDINEOFDaily. The new separate NOAA-20 daily product is noaacwN20VIIRSchlaDaily. Dates/providers must not be treated as simultaneous measurements. Some old products have been retired; no automated queries are sent to old endpoints. Kd(490) is a diffuse attenuation coefficient in m^-1, NOT NTU. SPM mg/L, chlorophyll mg/m³. Missing grid values are omitted, not replaced by zero. No interpolation across missing data. No additional independent land mask is applied to these datasets; coarse nearshore cells can appear on the land side of the simplified reference coastline. A finite provider value is not a field-validated measurement.
- Scientific maps use sampled actual provider cells. Exact coordinate/time matching of same-day three-sensor archive yields 1393 local valid matched cells.
- HAB screening is experimental: thresholded chlorophyll ratio relative to earlier sampled snapshots (not a climatology); cannot detect toxins, identify species, or confirm HAB or bathing-water safety.
- Imported sensors are user-provided data, not a live station feed; validate calibration and units independently.
- Natural Earth public-domain coastline: https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-coastline/.
- No operational health, fisheries, pollution or marine hazard warning is provided.

## Dynamic data
The workflow refreshes CRW station status, two CRW histories, and recent NOAA-20 chlorophyll global/Karnataka subsets independently. New snapshots are validated and atomically written to latest/; failed or older source results cannot replace a valid snapshot. The status file distinguishes refresh failures from archive availability. Initial CRW retrieval/refresh and NOAA-20 snapshot acquisition succeeded; subsequent NOAA chlorophyll refresh returned HTTP 502 and retry HTTP 404. The dated verified archive remains available.

## Rebuild
The compact package contains normalized scientific datasets, original indicator workbooks, footprints, raster crop and selected raw metadata. Original full grid responses and full global imagery are not bundled. Reacquire requested source responses using URL/hash logs in source_metadata/ before executing scripts/rebuild_coastal_v10j_reference.py. Raster crop can be reacquired with the optional raster requirements and scripts/crop_coastal_v10j_gmw.py raw_j (make the raw_j directory first). A different retrieval date may yield different provider output; verify hashes and preserve provenance. Rebuilding the KMZs from the bundled normalized data does not need network access.

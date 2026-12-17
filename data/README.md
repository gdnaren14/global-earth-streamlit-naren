# Data provenance and isolation
- data/historical/20261214_00Z: actual GFS/GFS-Wave GRIB2-derived historical 1° normalized model snapshot; native 0.25°. No real CAMS/ocean data there.
- data/historical/events_20261215: archived USGS, NOAA NHC and NOAA SWPC responses.
- data/demo/cams_composition: explicitly synthetic GRIB test pattern from 2000-01-01, seven fields (not observations or CAMS product). Separate manifest kind synthetic. Never copied into provider store or hosted site.
- data/latest: generated model-only manifest, empty before acquisition. CAMS authorized requests record seven-field raw file SHA-256, parameter IDs, run and valid UTC, native axes hash, units, interpretation and attribution. Display-grid values use nearest source cell, not local measurements. Manifest publish is single-writer.

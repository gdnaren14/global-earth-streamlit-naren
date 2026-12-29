# SEISMIC-V1.0D — Station connectivity and data quality
Cumulative V1.0C source add-on; preserve app.py, other modules, existing requirements and navigation. 12 new pages 190–201. Never use as an earthquake early warning system, prediction or structural-safety assessment.

## Repository placement
Extract ZIP into a temporary folder. Upload or merge its *contents* into repository root (not the enclosing ZIP or version folder).
- pages/190…201: place in pages/
- live_engine/seismic_v10d/: preserve package directory
- data/seismic_v10d/snapshots/: archived API responses, including reference MiniSEED/GeoCSV/StationXML; assets/ is coarse context only.
- google_earth/seismic_v10d/: KML layers; open locally in Google Earth Pro or upload to matching repo directory.
- scripts/, tests/, docs/, .github/workflows/: merge into matching directories.
- Merge requirements-seismic-v10d.txt into root requirements.txt; Python 3.12 tested. Do not overwrite app.py or requirements.txt. Replace the earlier seismic_pages loop with docs/navigation_seismic_v10d.py; keep unique page registration and other sections.
- In GitHub Actions, select "Refresh seismic station metadata and USGS recent catalogue", Run workflow. Requires write permission and a workflow allowed to commit to main. Schedule 03:37 UTC daily (09:07 IST), best effort; delays possible. Uses no keys. No continuous waveform downloads. Existing V1.0A/B workflows stay unchanged.
- Google Earth Pro: local layers work offline. Network links use repository raw main URLs after successful upload; public repository or separately authorized URL required. Hourly link refresh reads the last published daily snapshot. Not telemetry.

## Data and interpretation
- 190: EarthScope FDSN Station text, IU network subset and South India box 8–19° N, 72–81° E. Station epochs and metadata do not establish operational status. SY/synthetic-labelled source records excluded from real station map/export, retained in table.
- 191: on-demand exact NSLC and 1–600-second request, GeoCSV raw digital counts. A request can return no data, gaps, or errors. No periodic polling (use SeedLink for truly continuous streaming, pending separately validated integration).
- 192: MiniSEED decode (ObsPy), separate channel segments, no silent gap interpolation or calibration.
- 193: response-level StationXML; displays channel metadata, instrument sensitivity, units and count of response stages, but no response correction.
- 194: Welch PSD in counts²/Hz, only contiguous regularly sampled record. Not calibrated noise models.
- 195: provider service diagnostics and request result timestamps; not live station uptime.
- 196: timing gaps inferred from declared sample rate and observed timestamps between samples, not percentage of requested window. Off-grid, duplicate and reverse intervals flagged; flat runs and raw counts are not instrument health verdicts.
- 197: reported source depths in km and map.
- 198: exact source/id revision dedup followed by deterministic greedy complete-link candidate groups (at most one record per source), bounded time, distance, and depth; missing depth permits matching, ambiguous multiple group fits not merged. Order dependent; identities not confirmed and magnitudes not averaged.
- 199: single-provider spatiotemporal connected components; chaining possible. Descriptive clusters, not seismic risk/aftershock/forecast models.
- 200: lon/lat/depth scatter with depth positive downward; no terrain-scale geology. KML = surface projection and depth labels, not underground positioning.
- 201: town selector, radius, archived V1.0C NCS/EMSC/GFZ and historical USGS windows; alternatively latest scheduled USGS-only 30-day snapshot. Source counts not unique earthquakes. New USGS query on pages 197/199/200. Archive date and provenance shown; no local waveform verified.

## Reference files
The reference waveform is historical IU.ANMO.00.BHZ, Albuquerque New Mexico USA, Jan 1 2025 00:00–00:02 UTC. GeoCSV and MiniSEED each contain 4,800 samples at 40 Hz, raw digital counts equal; no detected internal timing gaps in the reference. StationXML is corresponding provider response metadata. This is NOT Karnataka data.
Regional USGS archive is bounded historical 2015–2025 (minimum reported magnitude 0, limit 2,000); the 30-day snapshot may contain zero reported events. No inference of absent activity from an empty feed. No verified KSNDMC/NCS station waveform, SeedLink, GNSS live streaming or Karnataka sensor calibration. Historical V1.0C archives preserved. Sources and request times in snapshots JSON.

## Commands
```bash
python -m pip install -r requirements-seismic-v10d.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10d_pages
python -m scripts.fetch_seismic_v10d --recent-only
python -m scripts.fetch_seismic_v10d --reference-wave
python -m scripts.build_seismic_v10d_graphics
streamlit run app.py
```
The --reference-wave option explicitly requests a historical sample and is not enabled by the workflow. Use only small, authorized provider requests; consult EarthScope terms, cite network/data providers.

## Provider documentation
- EarthScope FDSN https://service.earthscope.org/fdsnws/
- Dataselect https://service.earthscope.org/fdsnws/dataselect/1/
- Station https://service.earthscope.org/fdsnws/station/1/
- IU network data DOI https://doi.org/10.7914/SN/IU
- USGS API https://earthquake.usgs.gov/fdsnws/event/1/
- ObsPy https://docs.obspy.org/
- Natural Earth public-domain coastlines: https://www.naturalearthdata.com/about/terms-of-use/
- PB2002 tectonic geometry license and attribution in data/seismic/assets (unchanged).

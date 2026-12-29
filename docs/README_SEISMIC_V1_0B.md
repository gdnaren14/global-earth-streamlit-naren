# SEISMIC-V1.0B — Karnataka regional seismic ground-motion and tectonic research

Cumulative package retains all 34 files from the saved V1.0A Streamlit ZIP, adds 12 pages (166–177) and the V1.0B engine. No existing root app.py or requirements.txt is overwritten. Extract into repository root; merge requirements-seismic-v10b.txt into existing requirements.txt (resolve conflicts). Use docs/navigation_seismic_v10b.py to register pages 157–177.

## Modules and provenance
- 166 NCS: bounded read of the public RISEQ HTML table with exact schema, IST converted to UTC, detailed event link. Public webpage adapter, not a stable API. May be truncated; default query scope unknown. Fail closed if header/rows change. Use official page or manual import if unavailable.
- 167 KSNDMC: authorized CSV import and templates, no authenticated station connection.
- 168 EMSC / 169 GFZ: documented FDSN text requests, 30-day 8–19°N, 72–81°E box, distinct provider IDs, HTTP 204 treated as no reports (not an outage). Magnitude, type and contributor retained. Unknown event types not classified as earthquakes. No cross-provider summing or independent confirmation implied.
- 170 P/S: synthetic trace or user-uploaded calibrated acceleration, manually chosen picks. Not a validated phase classifier.
- 171 Response: optional ObsPy; single channel/contiguous miniSEED and matching StationXML or one-shot EarthScope request <=300 s. User-defined four frequency prefilter corners below Nyquist. Must validate correct instrument metadata/bandwidth; no continuous polling. Continuous streaming requires approved SeedLink access.
- 172 PGA: absolute peak from supplied calibrated acceleration (m/s²); convert to g using 9.80665 m/s²; one component.
- 173 PGV: absolute peak from calibrated velocity (m/s); optional EXPERIMENTAL baseline-corrected integration; cutoff and drift sensitivity disclosed.
- 174 GNSS: imported station ENU offsets (mm), linear unweighted trend, first/last displacement. Document reference frame and processing. Simulation is labeled. Not a live GNSS connection or prediction; no uncertainty/seasonal correction model.
- 175 fault overlay: user-provided licensed WGS84 lines, provenance documented; no new local fault geometry fabricated.
- 176 history: query EMSC or GFZ separately, <=366 days, <=2000 results, monthly report counts, possible truncation.
- 177 station dashboard: EarthScope regional station registry, includes historical and synthetic metadata classified separately. KSNDMC locations listed without invented station coordinates/status.

## Run
```
python -m pip install -r requirements-seismic-v10b.txt
python -m unittest discover -s tests -v
streamlit run app.py
```
App.py belongs to your own existing GitHub repo. To try new pages independently, use `python -m streamlit run pages/166_NCS_Regional_Earthquakes.py` from root.

## Automated catalogue updates
Add .github/workflows/update_seismic_v10b.yml on main. Actions -> Fetch alternative regional seismic catalogues -> Run workflow. Schedule twice/hour; GitHub delays possible. Set repository permissions for workflow to write repository contents. No provider API keys are needed for the public catalogue requests. A source failure preserves earlier files and records failure in refresh_status.json; source-specific times shown. If a scheduled job fails to push, run manually after resolving conflicts. Do not use this as an alert system.
Streamlit pages request cached data every 15 minutes while open, manual refresh possible. EarthScope waveform retrieval is intentionally one-shot only.
Google Earth open source-separated KML files from google_earth/seismic_v10b; network_links.kml requires the files to be published at their configured raw public GitHub paths. Only report locations, no measured local PGA/PGV overlays.
NCS/EMSC/GFZ snapshot data may be subject to provider attribution and terms; verify permitted redistribution before public hosting. The bundled probe is time-stamped; it is not live and cannot demonstrate full coverage.

## Official documentation
- NCS public catalogue: https://riseq.seismo.gov.in/riseq/earthquake/recent_earthquake
- NCS data supply: https://seismo.gov.in/datasupply
- KSNDMC: https://ksndmc.org/en/Activities/Geological
- EMSC: https://www.seismicportal.eu/fdsn-wsevent.html
- GFZ: https://geofon.gfz.de/waveform/webservices/fdsnws.php
- FDSN format: https://www.fdsn.org/webservices/
- EarthScope: https://service.earthscope.org/fdsnws/
- EarthScope waveform policy: https://service.earthscope.org/fdsnws/dataselect/docs/1/help/
- ObsPy: https://docs.obspy.org/
- GNSS: https://observablehq.com/@earthscope/gnss-data-access

Not a warning system or substitute for government bulletins. No conversion from PGA or PGV to magnitude or intensity is provided. No real waveform, instrument response or GNSS solution for the Karnataka event is claimed.

Optional demo image regeneration: pip install matplotlib; python -m scripts.plot_seismic_v10b_demo.

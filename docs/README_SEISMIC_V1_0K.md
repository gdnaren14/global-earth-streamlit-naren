# SEISMIC-V1.0K — Regional seismic observatory and official data integration
Additive upgrade of V1.0J. V1.0I pages still not included. Research/educational review; not an operational warning network, seismic prediction, or event-source classifier.

## Install
Merge the extracted package at the root of global-earth-streamlit-naren. If V1.0J is installed, use the incremental patch. Keep existing app.py, requirements.txt, secrets and other pages. Copy live_engine/seismic_v10k, pages 272–281, data/seismic_v10k, docs, scripts, tests, google_earth/seismic_v10k, .github/workflows/update_seismic_v10k.yml. Merge requirements-seismic-v10k.txt into requirements.txt (same dependencies as J). Replace only the seismic registration range with 157–281; see docs/navigation_seismic_v10k.py. Keep all other navigation groups and one navigation.run().
 
## Provider
USGS FDSN Event Web Service queries earthquakes within 8–19 N, 72–81 E in a rolling 30-day UTC interval, M≥0, 2000-record cap (not a completeness threshold). HTTP GET fixed official URL, timeouts, capped 4 MB body, no redirects, validation of location/time/IDs/type, optional provider count field checked if present. Accept HTTP 200 valid FeatureCollection or HTTP 204 empty. Snapshot contains exact raw response bytes as base64 with SHA-256 and rederived rows. Digest checks integrity, not identity or cryptographic provider authentication. At cap mark potentially truncated. Time stored UTC; retrieval timestamp is execution clock. Provider recorded zero events in the validated test retrieval; this is not confirmation that there was no shaking or that the M4.0 report was wrong. No association or source classification. Existing V1.0D archive 2015–2025 is separate, with eight records. Not a complete regional history.
NCS and KSNDMC portal/manual bulletin transcription only. No unsupported API, credentials or fabricated regional waveform. Actual source assessment remains pending.
 
## Automatic updates
Open repository Actions, select "Refresh regional USGS earthquake catalogue (V1.0K)", Run workflow. Requires the workflow file on the default branch and Actions permissions allowing contents write; branch protection may block direct push. Schedule 17 minutes past 00, 06, 12, 18 UTC (05:47, 11:47, 17:47, 23:47 IST); GitHub may delay or skip scheduled jobs. Workflow publishes only public snapshot JSON and derived latest KML after validated retrieval. On fetch/validation failure it exits before publication; published last good files remain. Each commit retains only rolling query (no append-only history beyond Git commits); Streamlit reads deployed copy. Page 274 permits manual provider query cached one hour in public app, does not write repository. Page 280 displays timestamps and freshness above 12 hours; no automatic browser timer. No secret required.
 
## Waveforms and metadata
Historical ANMO 1 January 2025 waveform from inherited V1.0D EarthScope export, 4800 samples, 40 Hz, one channel. Not the December Karnataka event; reference JSON and original files retained. MiniSEED 2 via ObsPy, max 2 MB, 24 trace segments, 250k samples after header preflight. StationXML max 2 MB, 500 channels, reject external entities/DTD; no miniSEED v3 guarantee, no response removal or calibration. View one segment at a time, max 5000 displayed samples. Match checks full trace epoch, channel ID and declared sample rate; response metadata present does not mean corrected measurements. Upload only authorized data on private deployment. New upload processing uses session memory, not public committed files or KML. Parsers are not a substitute for service isolation and private app controls.
 
## Google Earth Pro
Open google_earth/seismic_v10k/usgs_regional_historical.kml or usgs_regional_latest_snapshot.kml. Optional network_links.kml assumes public repository, exact main branch path. It checks every 21600 s; schedule and GitHub cache may delay. No live network link test in desktop. Public data only; do not upload private station/waveform data to public repo.
 
## Verification
python -m pip install -r requirements-seismic-v10k.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10k_pages
python -m scripts.refresh_seismic_v10k
The last command performs a real public query and rewrites only two V1.0K public files. Read provider timestamps, not an automatic alert.
 
## Documentation
USGS event queries https://earthquake.usgs.gov/fdsnws/event/1/
USGS GeoJSON summary https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php
FDSN StationXML https://docs.fdsn.org/projects/stationxml/en/latest/overview.html
FDSN miniSEED specification https://docs.fdsn.org/projects/miniseed3/en/latest/
GitHub scheduling https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule

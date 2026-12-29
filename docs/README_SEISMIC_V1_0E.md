# SEISMIC-V1.0E — Continuous seismic streaming and regional instrument monitoring

Cumulative V1.0D upgrade; keep the existing root app.py, other page groups and previous requirements. Extract the source ZIP and merge directories into repository root (do not upload a nested version directory). New pages 202–213. Update existing seismic registration range 157–213 (see docs/navigation_seismic_v10e.py). Merge requirements-seismic-v10e.txt into root requirements.txt. Python 3.12, Streamlit 1.69.0 and ObsPy 1.5.2 tested. All charts are CPU-rendered.

## Network configuration
EarthScope SeedLink v3/miniSEED 2: rtserve.earthscope.org:18000, plain TCP; no credentials. The service also documents TLS 18500 and WSS 443, but this implementation intentionally supports only legacy v3 data records, not TLS/v4. Confirm allowed network access, service terms, station channel availability and clock sync. DNS failed in the development environment; local controlled socket-pair server verifies the negotiation and historical payload, not provider live connectivity. No local Karnataka station telemetry, GNSS stream or validated regional magnitude calibration is bundled.

One collector per snapshot directory, CLI file lock. No wildcard channels: exact NET.STA.LOC.CHA. Duration 1–3600 seconds, one connection, no automatic reconnect. Socket reads limited to 5 seconds each, total timed capture deadline; OS DNS resolution may take additional time. Provider can reject or close a request. No continuous FDSN Dataselect polling. Empty, rejected, stale and closed sessions must not be treated as valid live data. On supported hosts restart manually only when justified; don't run concurrent collectors or rapidly reconnect. Runtime files are ignored by Git. If lock remains after a hard process termination, confirm no collector process is running before removing collector.lock.

## 1. Local setup (Windows PowerShell or Linux terminal)
```bash
python -m pip install -r requirements-seismic-v10e.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10e_pages
```
First offline replay, then external capture (one terminal):
```bash
python -m scripts.collect_seismic_v10e --replay
python -m scripts.collect_seismic_v10e --sid IU.ANMO.00.BHZ --duration 300 --retention 120
```
The second command starts a real provider request; use only public authorized data. IU.ANMO is a reference station in New Mexico, USA, not a Karnataka station. Actual available streams independent of historical metadata. The CLI atomically writes data/seismic_v10e/runtime/current.json as new packets arrive. A maximum of 120,000 samples retained per channel; retention time and memory cap both apply. Packet sequence IDs recorded, not used as per-channel missing-packet count. Missing internal samples estimated on the declared sample-time grid, no interpolation. Late samples within retained window may fill gaps; identical overlaps counted and conflicting overlaps preserve first value. Rate/epoch changes must be handled by restarting rather than mixing records.

## 2. Streamlit
In a second terminal in the same repo/host:
```bash
streamlit run app.py
```
Choose page 203, Local collector snapshot, optional five-second local refresh. On Community Cloud, historical replay works from the package. A collector on your Windows PC does NOT automatically share files with Streamlit Cloud. True remote display would require a separately operated authorized publisher/shared backend and deployment testing, not provided. No new GitHub Actions long-lived acquisition workflow; prior A/B/D workflows unchanged. Five-second local file refresh never means a five-second provider request.

## 3. Google Earth Pro
Open google_earth/seismic_v10e/historical_anmo_replay.kml and regional_station_metadata.kml offline. Actual snapshot locations exported only if unique matching provider station metadata epoch covers the retained time span. No fake geographic point for missing identity. Points are surface projections; station metadata is not live operational status.
```bash
python -m scripts.export_seismic_v10e_kml --replay
python -m scripts.export_seismic_v10e_kml --watch
```
Second command watches local runtime snapshot file only, regenerates runtime/current.kml and runtime/network_link.kml; stop with Ctrl+C. Open runtime/network_link.kml in Google Earth Pro on the same host; refresh interval 10 s, reads local absolute file URL. This local link is generated after extraction, not hard-coded in ZIP. KML XML validated; Google Earth desktop rendering/local refresh not tested in this environment. No public publication of live data.

## 4. Scientific processing
202 connection diagnostic; historical network DNS failure separate from replay. 203 local waveform viewer. 204 bounded buffer and synthetic gap/overlap demonstration. 205 signed packet age = UTC receipt clock - last-sample UTC; includes data production/buffering and clock differences, not one-way network latency. Historical replay uses explicitly simulated 2 s receipts. 206 contiguous-count spectrogram (Hann, 50% overlap). 207 ObsPy response removal with unique matching NSLC, full epoch and sample rate, counts response, user-selected pre-filter, 60 dB water level, taper. Response-corrected historical velocity is scientific processing of one trace, not physical sensor certification. 208 synchronized, user-provided calibrated E/N/U acceleration, existing synthetic fixture by default. 209 station metadata and distances. 210 a simple crest-factor waveform shape heuristic, not a trained earthquake classifier. 211 Wood–Anderson-compatible amplitude and regional reference supplied by user; no ML from raw counts or uncalibrated PGA, formula log10(A/A0)+station correction. 212 paired regular UTC bins, min eight overlaps per lag; positive lag compares GNSS[i+lag] with seismic[i]; synthetic reference, not causality or prediction. 213 integrated snapshot, station metadata, existing recent USGS catalogue. Catalogue counts are source results, not an absence of seismic activity.

All research pages are not an earthquake warning or structural safety system. Use official sources for safety decisions.

## Sources
- EarthScope SeedLink: https://docs.earthscope.org/service/seedlink
- EarthScope FDSN: https://service.earthscope.org/fdsnws/
- SeedLink protocol: https://www.seiscomp.de/doc/apps/seedlink.html
- ObsPy: https://docs.obspy.org/
- Historical IU network DOI: https://doi.org/10.7914/SN/IU
- Existing USGS catalogue and station archive metadata embedded; Natural Earth coastline attribution retained.

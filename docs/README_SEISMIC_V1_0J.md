# SEISMIC-V1.0J — Regional source verification
Additive release from latest completed V1.0H (V1.0I not built; no pages 250–261 are introduced). Research interface, not an official earthquake or blast classifier, hazard product or live alert.

## Upload to existing GitHub repository
Extract the Streamlit ZIP, merge the folders into global-earth-streamlit-naren on main. Do not upload the ZIP as the app. Preserve app.py, secrets and unrelated dependencies. New pages 262–271 go under pages/; package under live_engine/seismic_v10j/; fixtures under data/seismic_v10j/fixtures/. Copy tests/, scripts/, docs/, and google_earth/seismic_v10j/ to matching folders. Merge requirements-seismic-v10j.txt into root requirements.txt (same as H).
In root app.py replace the prior seismic page registration loop with docs/navigation_seismic_v10j.py (range 157 through 271; missing numbers skipped). Retain other groups, the Seismic Monitoring group, and exactly one st.navigation(...).run() or navigation.run() call. If using explicit lists, add all ten new files individually. Commit on the deployed branch and refresh/reboot Streamlit. Do not replace the existing root app.py.
Everything works with bundled case data, no network or tokens needed for new pages. Existing earlier stages retain their own configuration.

## Data
Bundled report A is transcribed from user-supplied bulletin: M4.0, 2026-12-22 07:20:21 IST (01:50:21 UTC), 12.926 N, 75.550 E, 5 km, Reviewed. Event type and agency not independently confirmed. Report B is an earlier secondary media-attributed KSNDMC report: M3.9, 07:20:33 IST, same reported coordinates and depth. Source URL included. No new official event retrieval or waveform. Time delta 12 s, numeric magnitude delta 0.1, location separation 0 km, depth delta 0 km. Magnitude scale unspecified. No automatic event matching. User-provided text is not an authenticated primary record.
The JSON template requires explicit source kind, source URL (optional HTTPS), IDs, UTC timestamp with offset, region, reported location, magnitude/type, depth, status and reported physical type. All input remains unverified even if transcribed from an authority. Synthetic rows excluded from summary. Summary is a report of claims, never a source verdict. Contradictory claims displayed for specialist review. The summary can combine separate events; it must not be treated as one-event association.
Authorized CSV viewer accepts station_id,channel,timestamp_utc,value,unit; 3 MB, 20k samples, 12 traces maximum, explicit timezone, consistent units per trace, unique timestamps. Sorted by trace, no interpolation or calibration. Cadence outliers are intervals exceeding 1.5 times median interval and are not authoritative gap flags. Synthetic format example consists of fictional sine traces, not seismic observations. Uploaded files processed only in session memory by new module; no new caching, persistence, remote transmission, or export of uploaded waveforms. Use authorized/private app access for sensitive files.
Manual progress checklist and declared authority reference cannot verify source type. No independent reviewer authentication. Seek official event identifier, source-type statement, original source documents and qualified review. No source discrimination thresholds, exposure calculations, or blast origin inference.

## Google Earth Pro
Open google_earth/seismic_v10j/dakshina_kannada_reported_event.kml. Marker is at the reported coordinates on surface, not a confirmed hypocentre, fault, hazard zone, or classified blast. KML only contains public supplied case, not uploaded files. Prior overlays retained.

## Local verification
python -m pip install -r requirements-seismic-v10j.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10j_pages

## Provider links
NCS https://riseq.seismo.gov.in/
KSNDMC https://ksndmc.org/en/Activities/Geological
USGS https://earthquake.usgs.gov/earthquakes/search/
EarthScope https://www.earthscope.org/
GFZ https://geofon.gfz.de/
No provider fetch or public endpoint accessibility implied by listed links.

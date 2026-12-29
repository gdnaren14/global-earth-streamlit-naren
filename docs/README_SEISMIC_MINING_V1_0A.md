# SEISMIC-MINING-V1.0A — regional seismic evidence review

Research/education only. No automatic natural-earthquake, quarry blast, or mining-induced earthquake determination; no operational alert or finding against a mine. Remains "Not independently established" even if all checklist items are operator-marked reviewed.

## Install in global-earth-streamlit-naren

Use the upgrade patch if V1.0L is installed. If not, use the cumulative seismic Streamlit ZIP, which includes V1.0L and earlier released seismic source/data. Merge directories at the repository root; do not upload a ZIP as a file or create a nested release directory. Other atmospheric, satellite, ocean and astronomy applications must be preserved, as they are not part of the seismic-only archive.

- app.py: replace root app.py after backup. The complete source package includes app.py at root. App discovers valid scripts without running each page. Earthquake & Seismic Monitoring always includes Seismic setup & data status, even if no numbered seismic scripts are found.
- pages/310–324: fifteen new applications (SM001–SM015). IDs 292–309 reserved, not expected. Existing 250–261 not released in baseline.
- live_engine/seismic_mining/: records, signals, review, graphics, exports, ui.
- data/seismic_mining/fixtures/: blank CSV template and documentation. No real site coordinates or logs bundled.
- google_earth/seismic_mining/: static review KMZ.
- scripts/, tests/, docs/: supporting code.
- Merge requirements-seismic-mining-v10a.txt into existing requirements.txt. Cumulative ZIP includes requirements.txt for a new seismic-only deployment, not to overwrite the dependencies of your other apps.
- If the repository still contains pages/239_STA_LTA_Event_Detection.py, rename to pages/239_Advanced_STA_LTA_Event_Detection.py; remove old name. The earlier page 181 has the same inferred URL as the old name. Cumulative ZIP includes renamed 239 with identical code bytes, and only that name. Some Streamlit versions can reject duplicate inferred URLs before app.py runs. Check for other collisions in your own repository.
- Deploy branch main, root app.py. Commit and reboot if necessary. On sidebar choose Earthquake & Seismic Monitoring > Seismic setup & data status. Expected count: 138 numbered seismic pages when all released packages installed; setup page is additional and not in numerical count. Diagnostic reports missing IDs, syntax issues and missing/empty required files, not runtime dependencies or provider authenticity.
- Local command: python -m pip install -r requirements.txt ; streamlit run app.py.

## Module mapping and data
SM001 (310) imports JSON using the V1.0J template. Bundled user/media transcriptions are not primary authenticated bulletins. Upload is operator-declared authority transcription, not authentication.
SM002 (311) imports a private authorized CSV with exact header record_id,site_label,latitude,longitude,start_utc,end_utc,record_reference. Require timezone-aware ISO 8601 dates; start<=end. Limit 1 MB and 1000 records. No specific industrial process details needed.
SM003 (312) geographic overlay of uploaded sites and reported event. Proximity is not a causal conclusion. Explicit private local KML export contains only labels/coordinates; do not upload to a public repository.
SM004 (313) historic ANMO archive example; not independently associated with the Karnataka event or labelled a natural earthquake. Users can select authorized loaded recordings or synthetic mathematical test signal.
SM005 (314) waveform intake with MiniSEED 2 or regular CSV station_id,channel,timestamp_utc,value,unit. Existing V1.0K caps 2 MB, 24 traces, 250k total samples; V1.0J CSV caps 3 MB, 20k rows/12 traces. Require >=8 samples per trace and regular cadence for CSV. Trace units raw or operator declared/unverified.
SM006 (315) analyst-selected nonoverlapping P/S-labeled sample windows, centered RMS ratio within one trace; no phase picker, calibrated source classifier, or threshold. Missing/zero denominator returns undefined.
SM007 (316) single-sided Hann-window mean-removed amplitude spectrum. DC/Nyquist normalization accounted for; units raw or declared.
SM008 (317) Hann-window PSD spectrogram, 50% overlap, 80 dB display span. Not a source discriminator.
SM009 (318) trace station labels, UTC start, cadence, count, duration and sample descriptors; plots first three. No shared-event verification, response removal or alignment. Use V1.0K StationXML metadata review separately.
SM010 (319) direct arithmetic interval around supplied depth and symmetric uncertainty; no confidence level or fitted hypocenter. Unknown uncertainty remains unknown; negative lower bound is not clipped.
SM011 (320) visualizes supplied six-component moment tensor in USE convention (r up, theta south, phi east); normalized for display, no inversion or interpretation. Default illustrative tensor, not an observation.
SM012 (321) inherited USGS selected earthquake-only regional archive, eight records in query window 2015–2025. Not comprehensive, no mining inventory or hazard analysis.
SM013 (322) descriptive geo-distance and absolute interval offset between one report and uploaded activity records. No ranking, automatic association or causal test. Neither timing nor location uncertainty is modeled; missing data do not establish absence.
SM014 (323) evidence checklist (not supplied / supplied unverified / expert review reported by operator); no probability score.
SM015 (324) integrated map, counts, checklist and neutral summary download, no private records included in summary. Always requires competent expert review.

No new real regional waveform, official primary bulletin, mining log, local quarry inventory or actual tensor solution acquired in this release. No automated mining-record API; the upload path is intentionally manual. No change to older USGS scheduled refresh. Use a private, access-controlled deployment for uploads; session variables are not committed and this release does not upload to a server outside the Streamlit host. No claim about availability of a particular provider service for a specific event.

## Google Earth Pro
Open mining_evidence_review.kmz in File > Open. Fifteen module folders contain research notes; public reported surface location and archived USGS placemarks, and optional historical/illustrative chart screen overlays SM004/007/008/011. Turn on folder and child overlay with checkbox. Default overlays off. This is a static evidence viewer; scientific calculations, upload and interactive review happen in Python/Streamlit (not computed by Google Earth). No real quarry or private records in the bundled KMZ. Rebuild using python -m scripts.export_seismic_mining. Optional private session sites KML via page 312, only when authorized.

## Scientific references
USGS routine mining evidence: https://earthquake.usgs.gov/data/mineblast/evidence.php
USGS event terminology and uncertainty: https://earthquake.usgs.gov/data/comcat/data-eventterms.php
KSNDMC geological monitoring: https://ksndmc.org/en/Activities/Geological
NCS data request: https://seismo.gov.in/datasupply
EarthScope: https://www.earthscope.org/
ObsPy beachball: https://docs.obspy.org/packages/autogen/obspy.imaging.beachball.beach.html
Caveats: source types can overlap in waveform appearance; correlation/absence of evidence alone cannot establish a cause. Check authority reports, uncertainty and source analysis.

## Verification
python -m unittest discover -s tests -v
python -m scripts.check_seismic_mining_pages
python -m scripts.check_seismic_mining_navigation
Tests check algorithms, input bounds, exports and UI; not an independent scientific classification or cloud/desktop deployment.

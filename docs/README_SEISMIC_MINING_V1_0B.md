# SEISMIC-MINING-V1.0B — Regional seismic evidence and official-record integration

Additive release over SEISMIC-MINING-V1.0A. This is an intake/review tool, not an operational source classifier or crime/industrial accountability finding. No primary local event bulletin, KSNDMC waveform, authorized mining log, or independent local source mechanism acquired. Source remains "Not independently established".

## Deployment
Merge into global-earth-streamlit-naren root. If V1.0A installed, extract upgrade patch. Otherwise use cumulative source, which contains 148 numbered seismic applications and the earlier released seismic datasets. Preserve unrelated weather, ocean, satellite, radiation and astronomy applications. Root app.py updated; backup old app first. Merge requirements-seismic-mining-v10b.txt rather than replacing other app dependencies. Cumulative ZIP includes root requirements.txt for a seismic-only deployment. Python 3.11+ recommended.
- pages/325–334: SM016–SM025.
- live_engine/seismic_mining_v10b/: evidence.py, response.py, ui.py, exports.py.
- data/seismic_mining_v10b/fixtures/: manifest and source report templates, request checklist.
- google_earth/seismic_mining_v10b/: regional_evidence_overview.kmz.
- docs, scripts, tests: merge into matching root directories.
- If old pages/239_STA_LTA_Event_Detection.py exists, rename to pages/239_Advanced_STA_LTA_Event_Detection.py and remove old name, to avoid duplicate route with page 181. Cumulative archive already has the corrected filename. Other route collisions in private repo not audited.
- In Streamlit select Earthquake & Seismic Monitoring > Seismic setup & data status. Group always present, including if pages missing. Expected 148 numbered applications, additional setup status page. Deploy main/root app.py. Reboot after commit.

## Evidence acquisition
NCS data portal https://seismo.gov.in/data-portal/ ; waveform request https://seismo.gov.in/datasupply (published service describes M5.5+ event waveforms; ask directly about the smaller reported event). KSNDMC geological monitoring https://ksndmc.org/en/Activities/Geological describes recording and reporting quarry-blast signals to officials. No automatic access to local private records is assumed. Contact authorities and request original event identifiers, instrument metadata, uncertainty, source review and authorized activity logs. Do not upload unauthorized/private documents to a public host or repository.

## Module workflow
SM016 (325): official source links and request checklist download. No requests sent.
SM017 (326): session-only evidence register. JSON manifest exact case_reference and records fields. Up to eight distinct basenames; one MiniSEED 2, one StationXML, one mining CSV, up to five source review JSON. Case reference/issuer are operator statements only. File SHA-256 must match supplied manifest, size limits and parse checks; any failure leaves previous session bundle unchanged. Python local helper: python -m scripts.hash_mining_evidence file1 file2. Copy hashes into manifest; replace all template placeholders. No automatic authenticity validation, digital signature, or authorization service. Clear session evidence through page, remove file uploader items manually too. For private use deploy with real access control; session processing is not a security boundary.
SM018 (327): authorized waveform preview; otherwise previously downloaded historical ANMO example. No event matching or calibration.
SM019 (328): match channel ID, full epoch and sample rate; response presence. Metadata consistency is not authentication or an instrument calibration certificate.
SM020 (329): nominal response-removal research. Requires >=128 finite contiguous samples, one covering StationXML channel epoch, matching sample rate, positive sensitivity, motion-input/recorded-count output units, response stages. Four explicit frequency corners ascending below Nyquist with second corner >= one Fourier bin. ObsPy response removal output VEL; 60 dB water level, mean removal/taper 5%. Filter suitability, count semantics, noise, timing, response correctness and amplitude uncertainty require expert review. The guard is not a calibration guarantee. Default demonstration on archived ANMO, local event not acquired. No PGA, PGV, Richter conversion or source classifier.
SM021 (330): displays authorized logs from manifest; V1.0A CSV schema record_id,site_label,latitude,longitude,start_utc,end_utc,record_reference. No inventory bundled.
SM022 (331): transcribed source-review JSON (report_id, issuer, event_reference, issued_utc, reported_source, method, uncertainty, reference). Labels: natural earthquake, direct industrial blast, mining-induced earthquake, other, undetermined. Different categories are flagged descriptively, not proof of contradiction or source. No private reports retained outside session.
SM023 (332): inherited eight USGS earthquake catalogue entries, selected 2015–2025 region, not complete or source matching.
SM024 (333): register audit: exact declared case/event matches and source-review reference/issuer matches; no factual attribution. JSON download counts only (no identifiers, raw files, locations, timestamps or source labels).
SM025 (334): integrated summary, static Google Earth export and redacted counts. No raw private uploads in KML/KMZ.

## Formats and integrity
Manifest JSON is a map with case_reference string and records array. Each record requires file, kind, sha256 (lowercase hex), issuer, record_reference, event_reference, received_utc (ISO UTC or offset). Extensions: waveform .mseed/.msd, station_metadata .xml, mining_activity .csv, source_report .json. Exact basenames, no paths. Waveform 2 MB; station XML 2 MB; up to 24 traces/250k samples and 500 station channels inherited validation; CSV 1 MB/1000 rows; source JSON 100 KB.
The provided manifest has deliberately nonmatching placeholder hash and example claims; replace with authorized actual bytes. Hash match establishes integrity relative to operator manifest, not official origin.
FDSN archived public waveform provenance in data/seismic_v10d/snapshots/waveform_reference.json; IU.ANMO.00.BHZ, 1 Jan 2025, 4800 samples, 40 Hz, matching historical StationXML. Response example is not a local regional event or measured site ground-motion result.
ObsPy tutorial https://docs.obspy.org/ and FDSN StationXML https://docs.fdsn.org/projects/stationxml/en/latest/ . Source interpretation requires independent review.

## Google Earth Pro
Open regional_evidence_overview.kmz. Ten module folders, historical USGS placemarks, separately labelled user-report location, optional historical response-correction chart in SM020 (enable folder and child). This is static review; scientific computation and authorized uploads are in Streamlit, not Google Earth. No private site records or asserted source type in bundled KMZ. Regenerate python -m scripts.export_seismic_mining_v10b.
## Verification
python -m unittest discover -s tests -v
python -m scripts.check_seismic_mining_v10b_pages
python -m scripts.check_seismic_mining_v10b_navigation
Local tests do not prove scientific attribution or production deployment.

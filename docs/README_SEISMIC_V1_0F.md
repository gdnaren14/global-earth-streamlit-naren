# SEISMIC-V1.0F — Remote gateway and hosted dashboard integration
Cumulative add-on to V1.0E. Preserve root app.py and earlier requirements. Merge extracted directories into root, add pages 214–225, replace existing seismic registration range 157–225. Merge requirements-seismic-v10f.txt. No new GitHub workflow; previous earthquake catalogue workflows unchanged. This is an authenticated research prototype, not a production-audited service or earthquake warning system.

## Architecture and data policy
Collector -> station-specific token-authenticated POST -> FastAPI -> single-host SQLite WAL -> read-only API -> Streamlit / explicit local KML export. One station registration per exact NSLC and source class. Station coordinates and provenance are operator declarations, not independent instrument verification. Four source kinds: historical_replay (counts), seedlink_capture (counts), synthetic_acceleration (m/s²), user_calibrated_acceleration (m/s²). Demo classes cannot be submitted to another class's station. Sensor accuracy, actual location and clock synchronization remain operator responsibilities. Use only authorized data and station positions. No raw ADC/magnitude inference and no inferred earthquake correlation. KML export opt-in only.

## 1. Local Windows test
Open PowerShell in the repository directory, Python 3.12:
```powershell
python -m pip install -r requirements-seismic-v10f.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10f_loopback
python -m scripts.check_seismic_v10f_pages
```
Start gateway in a terminal after setting distinct random tokens (keep them securely in password store; never paste tokens into GitHub, chat or public logs):
```powershell
$env:SEISMIC_ADMIN_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:SEISMIC_READ_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m scripts.serve_seismic_v10f
```
Gateway binds 127.0.0.1:8765. In another terminal set SEISMIC_GATEWAY_URL=http://127.0.0.1:8765 (default); use hidden prompt for admin token, save the returned unique station credential securely.
```powershell
python -m scripts.manage_seismic_v10f register --station-file data/seismic_v10f/fixtures/register_ANMO-REPLAY.json
python -m scripts.collect_seismic_v10e --replay
python -m scripts.publish_seismic_v10f --station-id ANMO-REPLAY
```
The above publishes historical *replay*, not live. To register a calibrated field channel, prepare your own station JSON with exact metadata and source kind, not synthetic template relabelled as measured data. Use separate station for seedlink_capture, historical_replay, or calibrated acceleration; the prior SeedLink live connection was not verified. Start actual V1.0E collector on a network-approved host, then publisher --watch; publisher sends periodic local snapshot changes and heartbeat, not repeated FDSN calls. Stop with Ctrl+C. Non-transient credential, schema or quota error stops publisher rather than repeated retries. Collector connection duration and station availability still limit operation.

## 2. Host actual gateway remotely
Provision your own authorized one-host VM or service with persistent local disk, domain and TLS certificate. Gateway listens on loopback only; put a configured HTTPS reverse proxy in front. Templates in deployment/seismic_v10f are examples requiring real host paths/domain/certificate, dedicated OS user, permissions, firewall, rate/request limits and service hardening. Do not publicly expose plaintext port 8765, tokens, private station records or SQLite. Use Linux systemd example optionally; host service files not deployed/tested here. Require strong secrets, protect server environment file (0600 on Unix), rotate station credentials when compromised; admin and read keys are independent, station token hash only stored in DB. Admin rotate enables a disabled registration, disable denies subsequent writes. All scientific GET endpoints require read credential; all readers can read all registered records, so this is single organization, not multi-tenant. Read token should be available to the server only. Independently review security, privacy, backups and operational limits before internet exposure. SQLite WAL only on same host local filesystem; keep persistent DB directory secured, back up via SQLite online backup or stopped service, not arbitrary file copy under active WAL.

## 3. Connect existing Streamlit Cloud
Upload sources, do NOT upload runtime or secrets. In your private Community Cloud app settings (Secrets), set:
```toml
SEISMIC_GATEWAY_URL = "https://your-owned-gateway-domain"
SEISMIC_READ_TOKEN = "your-read-only-token"
```
Never set admin/station credential in Streamlit. Select Configured remote gateway inside page 214 or 225. Click Refresh gateway for fresh server read; other widgets rerun page. Default mode is bundled demonstration and never calls remote. Your Windows localhost is unreachable by cloud app; a separately accessible HTTPS host is required. Read token protects gateway but does not authenticate Streamlit viewers; only allow authorized app users. URL is operator configured; HTTP allowed only local loopback, redirects denied, TLS verification enabled. No external cloud endpoint provisioned, no GitHub or Streamlit deployment performed.

## 4. Google Earth Pro
Offline KML in google_earth/seismic_v10f/demo_station_registry.kml has historical ANMO and two illustrative regional coordinates. To obtain an authorized remote registry export, on local PC set gateway URL and read token (hidden prompt supported):
```powershell
python -m scripts.export_seismic_v10f_kml
```
Open data/seismic_v10f/runtime/stations.kml. No token in KML, no public upload or authenticated browser network link. Export includes only opt-in registry positions, labels, data type and sample time; no actual telemetry inferred or waveform arrays embedded. Refresh by repeating explicit export (desktop rendering not tested).

## 5. Archive, limits and API
Health is public service identity only. Bearer auth on /v1/stations (GET read, POST admin), /v1/stations/{id}/rotate or disable (admin), /v1/telemetry/{id}, /v1/heartbeat/{id} (station), /v1/stats, /v1/stations/{id}/history?limit=30&offset=0, /v1/stations/{id}/latest, /v1/stations/{id}/waveforms/{packet_id} (read). Body <=6,000,000 bytes, station <=50, snapshots <=2000 per station, logical payload archive quota 100MB (SQLite/WAL overhead additional), max 120000 samples/snapshot, sample rate <=1000 Hz, 24h max span, future tolerance 300s. Explicit nonfinite/duplicate/off-grid/units/source mismatches rejected. Canonical payload SHA256 per station prevents duplicate snapshots, not overlapping windows: do not add sample counts as unique coverage. Latest uses newest *sample end*, independent of receipt ordering. Heartbeat and sample freshness separate; ages signed, clock mismatch possible; a successful heartbeat does not establish station health. Storage quota refusal, no silent deletion; operator backup and retention plan needed.

## 6. Demonstration and checks
Default data are historical real ANMO waveform from V1.0D/E and synthetic Hassan/Sakleshpur-area records at illustrative town coordinates. Receipt and heartbeat fixture times simulated. The bundled demo_archive.sqlite is inspection-only (all station credentials disabled); never use it to initialize a production gateway. Local controlled HTTP round-trip registers 3, accepts 5 snapshots, rejects 3 duplicates idempotently, denies cross-station/reader writes and old rotated token, exact readback; no external live station. Synchronization compares common timestamps and equal source/rate/units only, no interpolation. Independent event catalogue is from previous USGS archive. Accelerometer adapter consumes *already calibrated* timestamped SI CSV. No hardware integration or actual local motion measurement verified. GPU/WebGL not required.

## Sources
FastAPI HTTPS: https://fastapi.tiangolo.com/deployment/https/
Streamlit secrets: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
SQLite WAL: https://www.sqlite.org/wal.html
EarthScope historical network DOI: https://doi.org/10.7914/SN/IU

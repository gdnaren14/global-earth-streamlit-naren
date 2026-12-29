# SEISMIC-V1.0G — Field telemetry and instrument quality monitoring
Cumulative V1.0F upgrade, pages 226–237. The V1.0F API and storage schema are unchanged. Run the existing gateway and the new diagnostics client; no server migration required. This is a research prototype, not a safety-critical warning system or an earthquake predictor.

## Installation and navigation
Extract into the repository root, preserving current app.py and all other applications. Copy live_engine/seismic_v10g, pages 226–237, data/seismic_v10g/fixtures, google_earth/seismic_v10g, scripts, tests and docs. Keep runtime and actual private data out of GitHub. Merge requirements-seismic-v10g.txt into requirements.txt; no extra dependencies beyond V1.0F. Replace the prior seismic navigation registration block (157–225) with the snippet in docs/navigation_seismic_v10g.py (157–237). Keep one st.navigation invocation. Commit the changes, allow Streamlit Cloud to redeploy, reboot if needed. No new GitHub Actions workflow.

## Modes and operational controls
Bundled quality demonstration uses a historical real ANMO record from the USA, synthetic town-centre records for Hassan, Sakleshpur and Chikkamagaluru, fictional clock evidence and calibration metadata. Reference time is 2025-01-01 UTC, not current local time. Demo JSON registry includes simulated enabled states, whereas the inspection SQLite archive has all credentials disabled and scrubbed. Never use that database as a live gateway archive.
Remote mode reads a compatible V1.0F authorized HTTPS gateway with SEISMIC_GATEWAY_URL and SEISMIC_READ_TOKEN in Streamlit secrets (local HTTP loopback allowed only for testing). Gateway reader is single organization and can see all records; make the app private/authorized. No raw station/admin token in Streamlit; no public uploads. Default demo has no network requests; remote diagnostics use explicit radio choice and Refresh gateway. Page 237 has optional 30-second fragment refresh while an active session is viewing it; this DOES NOT run data acquisition or update all pages in background. Provider-specific calibration and timing APIs are not connected.

## Quality algorithms and restrictions
* 226: archive receipts sorted by gateway receive time, compared against sample-end order; ties indeterminate. V1.0F has content hashes, not physical transport sequence numbers. This flags late older windows, DOES NOT infer packet loss or transport numbering.
* 227: validate imported GPS/NTP/PTP/manual evidence CSV (exact header in fixture). Source, lock, offset, uncertainty and timestamp declared by operator. Negative age flagged, 3600s default staleness, abs(offset)+uncertainty vs selected threshold (5ms default). No lock inferred from sample cadence or NTP queried on user's machine.
* 228 and 229: analyze 1–8 same NSLC, same source, units and rate windows (max 960000 samples). Convert timestamps to integer grid within floating-point tolerance, union repeated ticks, retain conflict count for different values at same tick, calculate gaps within earliest–latest observed grid. No interpolation. Coverage unique/expected includes conflicting ticks as observed, not necessarily trustworthy. A gap in selected archive may exist in unselected windows; not station uptime. First 1000 gap intervals displayed, total exact.
* 230: import calibration metadata only, validity according to supplied date interval. No transfer function applied, no actual calibration certificate or metrological traceability verified. Counts remain counts.
* 231: Welch PSD of longest contiguous segment (at least 32 samples; <=256 FFT segment size), mean-detrended, retains units and labels excluded samples. It includes signal and noise, not independently measured sensor noise. No magnitude estimation.
* 232: distinguish heartbeat, receipt and sample end ages, negative age means possible clock inconsistency, unknown ages remain unknown. Default age thresholds 120s heartbeat and 300s sample/receipt, configurable, not warning limits. Historical and synthetic always labelled as such.
* 233: explicit 3 bounded read-only requests in remote mode report elapsed client-to-gateway response time, not one-way sensor delay; sample-end-to-receipt includes buffer/replay/clock effects. No measured network RTT for bundled fixture.
* 234: exact offline retention plan based on receipt-time cutoff, preserve latest sample-end window per station. Dashboard only previews demo, remote shows storage and local CLI instructions, never deletes.
* 235: verify database schema, SQLite integrity, FK relations, canonical payload hashes, units and sample summaries. Backup using SQLite Connection.backup. Restore to new path with all credentials disabled, rotate after operator review. Sensitive files, encrypt at rest and keep private. No cloud/shared backup automatic publishing.
* 236–237: regional maps and quality tables; KML opt-in only. Registry locations and status not verified. KML shows no raw waveform or credentials. Refresh explicit download. No Earth desktop rendering verified.

## Offline archive maintenance (operator only)
Stop gateway, publisher and collector before maintenance. Work in a protected directory outside Git repository; the example source paths refer to the V1.0F local database. In production, use the actual configured persistent path. Only trusted SQLite archives supported. The maintenance commands use a fresh destination and refuse overwrites/sidecars; apply does not delete source files, but DOES permanently remove selected rows from active archive after verified backup. Quota is logical payload bytes; deleting rows does not promise physical disk shrinkage. Review cutoff and plan before apply. Keep private backups outside Git.
```powershell
python -m scripts.maintain_seismic_v10g audit --db data/seismic_v10f/runtime/archive.sqlite
python -m scripts.maintain_seismic_v10g backup --db data/seismic_v10f/runtime/archive.sqlite --out private_backup.sqlite
python -m scripts.maintain_seismic_v10g preview --db data/seismic_v10f/runtime/archive.sqlite --cutoff-utc 2026-01-01T00:00:00Z
```
The date is illustrative, not a recommended retention period. Review output and choose actual cutoff. Only after deciding to remove older receipts, use the following with an unused backup path:
```powershell
python -m scripts.maintain_seismic_v10g prune --db data/seismic_v10f/runtime/archive.sqlite --cutoff-utc 2026-01-01T00:00:00Z --out fresh_pre_prune_backup.sqlite --apply
```
Restore to NEW file, verify, and explicitly configure the gateway to use it if required:
```powershell
python -m scripts.maintain_seismic_v10g restore --db private_backup.sqlite --out restored_archive.sqlite
python -m scripts.maintain_seismic_v10g audit --db restored_archive.sqlite
```
All restored station credentials disabled; rotate via V1.0F administrator CLI only after review. Do not restore over an active file. Future archive collection requires adequate disk and retention policies.

## Local verification and demo
```powershell
python -m pip install -r requirements-seismic-v10g.txt
python -m scripts.build_seismic_v10g_demo
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10g_pages
python -m scripts.check_seismic_v10g_loopback
```
Build rewrites generated fixture files only. Integration uses local HTTP and synthetic/historical records; no cloud or regional station tests. No live GPS/NTP clock verification. Google Earth Pro: open google_earth/seismic_v10g/regional_station_quality.kml or page 236 export. Actual providers must be configured, licensed/authorized and independently verified.

## Technical references
SQLite Online Backup API: https://www.sqlite.org/backup.html
Python sqlite3 backup: https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup
SciPy Welch PSD: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html
Streamlit fragments: https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment

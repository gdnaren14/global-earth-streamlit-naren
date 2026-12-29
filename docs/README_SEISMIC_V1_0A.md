# SEISMIC-V1.0A | Karnataka regional seismic digital twin

Additive patch for global-earth-streamlit-naren, following pages 155 and 156. No replacement of existing app.py, requirements.txt, or other pages. Reserve 157–165 only if free in your current repository. Back up any existing files with the same paths.

## Install
Unzip; merge .github, live_engine, pages, data, google_earth, scripts, tests and docs into matching repository folders. Do NOT upload only the zip.
Add or update these existing root requirements.txt lines without removing other packages:
```
streamlit>=1.40,<2
plotly>=5.24,<7
```
Never rely on requirements-seismic-v10a.txt alone for Community Cloud's build.
Register the pages using the snippet docs/navigation_seismic_v10a.py, copying the code into root app.py (not running it in docs). Insert before st.navigation. Add the resulting pages list into your navigation dictionary under "Seismic Monitoring". Keep existing groups. If using legacy auto-discovery without st.navigation, pages/*.py appear automatically. Ensure only one st.navigation call.
Then commit to main and reboot Streamlit if needed.

## Pages
157 Karnataka catalogue; 158 tectonic geology; 159 Hassan; 160 Chikkamagaluru; 161 Sakleshpur; 162 density; 163 calibrated waveform upload; 164 status and separate manual source report CSV; 165 magnitude calculator.
All 3 towns have configurable 25–500 km search radius. Today follows IST (UTC+05:30), not host time. User can also choose rolling day/week/month windows. Feed scope and reported-magnitude selection are shown; reports outside the rolling provider window cannot be recovered. Minimum slider filters null magnitudes out. No event is assumed when unavailable. API errors are distinct from zero results; a repository snapshot fallback is labeled ARCHIVE.
Plotly SVG coordinate plots avoid Cesium/WebGL. They are lat/lon plots, not street basemaps. Geological page includes original diagrams and a published PB2002 plate-boundary coordinate map. The actual geometry is bundled with ODC-BY licence and attribution. Optional USGS plate layer live retrieval; static plate geometry is not real-time crust displacement. Local fault geometry requires validated GSI/GEM WGS84 GeoJSON (line/multiline). No local fault traces are invented. The map must not be used for local fault confirmation.

## Data and automation
- USGS direct JSON feeds are fetched once per 60s cache interval while the page/session is active. Feed provider time and local retrieval time shown. USGS may omit small Indian events.
- NCS and KSNDMC are important primary regional monitoring sources. Direct NCS public page is linked; no verified stable machine API. A manual transcription from authoritative report can use data/seismic/regional_event_import.csv; ISO timestamps must contain timezone. The app does not claim the transcription is verified. It is not automatically joined with USGS.
- EMSC, GFZ, GNSS, and waveform sources are listed in status page but not auto-ingested in this patch; acquiring continuous seismic or GNSS data requires confirmed accessible station/channel metadata and permissions. NCS data request https://seismo.gov.in/datasupply.
- No Copernicus or API secrets are needed for USGS. No crude conversion from raw accelerometer readings to ML. Calibrated Wood-Anderson-equivalent horizontal amplitude, station/distance-specific A0 and correction required. Mw needs independent seismic moment in N m.
- .github/workflows/update_seismic_v10a.yml: Actions > Fetch and publish Karnataka seismic data > Run workflow > main > Run workflow. Default branch must contain the YAML. Scheduled at :17 and :47 UTC; may be delayed or disabled. Repo must allow Actions bot contents write; Settings > Actions > General > Workflow permissions; branch protection may require an alternate publication route. Scheduled workflow saves feed snapshots into data/seismic/latest and local region KML into google_earth/seismic. Never publishes a fabricated result, and a failed step does not commit partial snapshots. Repeated snapshots increase repository history; consider external object hosting for sustained high-frequency operations. Direct page still attempts USGS even if background workflow is disabled. The repository snapshot is not live when fallback used.
- For Google Earth Pro use google_earth/seismic/README.md.

## Local checks
```
python -m pip install -r requirements-seismic-v10a.txt
python -m unittest discover -s tests -p test_seismic_v10a.py -v
streamlit run app.py
python -m scripts.update_seismic_v10a
```
Last command needs internet and writes provider snapshots and KML. Without existing app.py, use a standalone test: streamlit run pages/157_Live_Karnataka_Earthquakes.py from repo root (PYTHONPATH=. if needed).

## Limitations
Not an earthquake warning system, earthquake prediction, hazard analysis or fault-location determination. Epicentral distance is horizontal great-circle distance, not hypocentral. Density divides selected report count by full spherical cell area; edge cells are partially sampled; no recurrence/risk interpretation. USGS feed data are preliminary or revised and have variable completeness; do not interpret no match as safe. GNSS displacement requires validated reference frame, processing and station data. No authoritative local Karnataka fault layer is bundled; obtain GSI/GEM and attribute the licence. Data availability may vary indefinitely. Visuals are not emergency guidance. 

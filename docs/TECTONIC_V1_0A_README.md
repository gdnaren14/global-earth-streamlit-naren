# TECTONIC-V1.0A
India and Karnataka tectonic atlas, dynamic reported-earthquake catalogue, and Google Earth Pro export.

## GitHub installation
Use the Upgrade Patch for an existing project, or the cumulative Streamlit ZIP that retains the previous V1.0B seismic/mining sources. Extract first; do not upload the ZIP. Merge paths directly at the root of global-earth-streamlit-naren. Replace root app.py with the included revision. Do not create a parallel app(7).py. Add the new numbered scripts 335 to 349 to pages/, the tectonic_v10a modules to live_engine/, the data files to data/tectonic_v10a/, Google Earth exports to google_earth/tectonic_v10a/, and scripts/tests/docs to their respective root directories. Keep unrelated weather, astronomical, satellite and radiation pages; merge requirements entries (streamlit>=1.37 and matplotlib>=3.7) into your existing requirements.txt, do not overwrite your existing dependency inventory with a two-line requirements file.

Important: the earlier legacy 181_STA_LTA_Event_Detection.py and 239_STA_LTA_Event_Detection.py infer the same URL. Retain 181_STA_LTA_Event_Detection.py and 239_Advanced_STA_LTA_Event_Detection.py; remove old 239_STA_LTA_Event_Detection.py if the advanced replacement already exists, otherwise rename old 239. This is needed even when custom navigation supplies unique URLs because legacy discovery may run first. Run python scripts/audit_tectonic_pages.py locally to check potential additional duplicate slugs (conservative heuristic). Do not delete unrelated pages.

Commit to main and verify the Streamlit deployment points to root app.py. Reboot and refresh. The home page links to new TECTONIC-V1.0A explorer and all Karnataka districts under Earthquake & Seismic Monitoring. The cumulative source has 163 numbered seismic page scripts; the actual registered number may differ if you installed other pages. The patch alone contains the 15 new scripts, and old files will be diagnosed as missing if the earlier packages are not installed.

## Streamlit local startup
From extracted directory, Python 3.11 or 3.12 recommended for the older scientific dependencies.
    python -m pip install -r requirements-tectonic-v10a.txt
    streamlit run app.py
Install the full existing requirements.txt for the inherited pages. TECTONIC pages require Streamlit and matplotlib only; other modules depend on other packages. Live internet access to earthquake.usgs.gov required for live queries.
 
## Dynamic single-page explorer
Open page 349 Tectonic Integrated Live Explorer. Choose area, lookback, minimum magnitude, depth and magnitude classes; press Fetch fresh provider data to clear cache. Five-minute auto-refresh uses st.fragment only while an active session is open. Filter changes and refresh redraw the embedded map and may reset its pan/zoom. Click a marker to show longitude, latitude, magnitude, depth, date; click regional labels for reference details; drag to pan, scroll or use buttons to zoom. The embedded 2D canvas needs no WebGL, no external tiles. Natural Earth simplified coastline is an orientation aid, not boundary surveying.
- Event facts: provider origin time in UTC and IST, depth, status, magnitude type, link.
- Map and coordinates: layers and event filters.
- Nearby: great-circle distance from the selected epicentre within current query/filter.
- Felt report links: submit directly to official provider; app collects no personal data.
- Felt summary: USGS provider fields only; null means unavailable.
- Separate NCS reviewed reference screen includes the requested bulletin and all five official links. Fixed snapshot is labeled; opening official provider link checks current revisions. It is not automatically linked to USGS IDs.
- All 31 Karnataka districts: geographic reference HQ points, contextual geology, not district polygons or authoritative fault mapping.

## Standalone SPA and Google Earth live KML
The Google Earth package is independent and requires Python standard library only.
    python scripts/serve_tectonic.py
Browser: http://127.0.0.1:8765/ (client fetches JSON asynchronously without full page navigation; updates each 300 s; live map only).
Google Earth Pro: File > Open > google_earth/tectonic_v10a/india_tectonic_atlas.kmz
Open ncs_reviewed_event.kmz for the fixed NCS reference.
Open live_network_link.kml while the local server runs. Each five minutes Google Earth requests http://127.0.0.1:8765/live_events.kml; default South Asia, 7 days. For Karnataka, edit href in a copy to http://127.0.0.1:8765/live_events.kml?scope=Karnataka%20and%20surroundings (XML escaped if adding further query parameters). If the provider fails the server responds HTTP 503, not fabricated observations; Google Earth may retain its previous layer. Download static export from Streamlit when appropriate. If a public live KML is needed, deploy the same service to an independently managed HTTPS host after adding appropriate auth/rate limits; Streamlit does not expose this local HTTP service to external Google Earth clients.

## All modules
TECT001 (335): PB2002 globe-scale atlas, all 52 plate names and codes.
TECT002 (336): India-associated country/offshore tags (not legal country polygon clipping; global browsing is by plate code).
TECT003 (337): Indian Plate 11 boundary records, 5 neighbours.
TECT004 (338): 22 proposed regional labels.
TECT005 (339): Himalayan regional labels.
TECT006 (340): Andaman and Nicobar subduction context.
TECT007 (341): 15 intraplate region labels.
TECT008 (342): 31 Karnataka districts; all are within the Indian Plate at PB2002 scale.
TECT009 (343): live USGS catalogue search.
TECT010 (344): selectable historical catalogue lookback up to 365 days.
TECT011 (345): nearest modeled plate boundary great-circle segment distance.
TECT012 (346): longitude-depth hypocentre projection in a latitude corridor, not tomography or a geological subsurface model.
TECT013 (347): named regional boundary labels.
TECT014 (348): KMZ snapshot and local live KML NetworkLink.
TECT015 (349): integrated live explorer including NCS, regions, Karnataka and status.

## Sources and limits
PB2002, Bird 2003, doi:10.1029/2001GC000252, https://github.com/fraxen/tectonicplates, ODC-BY 1.0. 241 line records in the bundled conversion, 52 global plates, Indian Plate 11 records. See attribution files. Plate names from Bird model and geodetic literature (https://doi.org/10.1029/2011GC003751). Natural Earth coastline public domain. Regional labels are authored approximate monitoring groupings, not official provinces or exact line segment names. Plate count and dataset line count differ from administrative country counts. Modern models may differ from PB2002. Indian tectonic setting: https://doi.org/10.1038/s41598-017-11697-w ; IISc https://ceas.iisc.ac.in/~aghosh/Singh_Ghosh_jgr19.pdf ; GSI https://www.gsi.gov.in/.
Karnataka district directory https://karnataka.s3waas.gov.in/ and https://mandya.nic.in/ ; Bengaluru South naming https://bengalurusouth.nic.in/en/about-district/ . District coordinates and broad geology contexts are approximate reference data, not GSI district-by-district surveyed bedrock units.
USGS live feed and catalogue https://earthquake.usgs.gov/fdsnws/event/1/ ; https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php . Region boxes are not country borders and catalogue completeness varies. No prediction or event-source causation. No direct real-time NCS API integration; official provided reviewed bulletin verified separately: https://riseq.seismo.gov.in/riseq/earthquake/event/aEU0QS9iS2xnMHVVUzVOVFFEMmYxdz09/Reviewed .
Depth classes use continuous intervals ≤30, (30,70], (70,150], (150,300], >300; abbreviated labels 31–70 etc. Magnitude bins use actual values <3, [3,4), [4,5), [5,6), [6,7), ≥7; magnitude type retained.
Tests: python -m unittest discover -s tests -p "test_tectonic*.py" -v. Provider parsing and local HTTP tested using mock responses. Do not interpret synthetic fixtures as catalogued earthquakes. No official risk zoning, mining attribution, or definitive fault mechanism.

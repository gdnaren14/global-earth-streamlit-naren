# TECTONIC-V1.0B — Regional Geological GIS and Seismic Catalogue Integration

This is an implementation extension to TECTONIC-V1.0A. Run the 10 new page scripts under the existing Global Earth Digital Twin root app. It is a research catalogue viewer, not an early-warning, seismic risk, or causal-attribution system.

## Dependencies and deployment
Existing project: extract the upgrade patch, merge the contained directories at repository root, replace **root app.py**, and preserve unrelated pages, engines, data and requirements. Add streamlit>=1.37 and matplotlib>=3.7 if missing. V1.0A engine and datasets must already exist, or use the cumulative source package. The cumulative package contains 173 numbered seismic pages, not your separately installed atmospheric, radiation or satellite applications. The included app dynamically discovers the existing pages; TECTONIC-V1.0B home link and 350–359 appear in Earthquake & Seismic Monitoring. 
Before startup, retain 181_STA_LTA_Event_Detection.py and 239_Advanced_STA_LTA_Event_Detection.py, removing obsolete 239_STA_LTA_Event_Detection.py (or rename it if advanced is absent). Run python scripts/audit_tectonic_pages.py to inspect potential legacy navigation collisions.
Use Streamlit root app.py on main, commit, reboot. Local: python -m pip install -r requirements-tectonic-v10b.txt ; streamlit run app.py. Use Python 3.11 or 3.12 for the inherited scientific dependencies.

## Modules
| ID | Page | Feature |
|---|---:|---|
| TECT016 | 350 | Authorized NCS catalogue adapter and CSV import |
| TECT017 | 351 | District GeoJSON/KML import and 31-name coverage audit |
| TECT018 | 352 | GSI fault lines and geological-unit polygon import |
| TECT019 | 353 | District polygon epicentre selection and monthly catalogue |
| TECT020 | 354 | FDSN station metadata and imported heartbeat freshness |
| TECT021 | 355 | Actual USGS ShakeMap MMI contour retrieval |
| TECT022 | 356 | Interactive catalogue timeline playback |
| TECT023 | 357 | Regional hypocentre transect and optional elevation profile |
| TECT024 | 358 | GIS and time-enabled KML/KMZ exporter |
| TECT025 | 359 | Integrated live regional GIS monitor and provenance manifest |

## Official source workflows
1. NCS: https://seismo.gov.in/datasupply and https://seismo.gov.in/technical_reports_earthquake_data — make formal request and follow undertaking/data request steps. https://riseq.seismo.gov.in/ is the public earthquake portal. No documented public live catalogue API or credentials were supplied. No interception or undocumented endpoints are used. Page 350 imports normalized CSV after operator provenance and permission confirmation. Required header: event_id,time,latitude,longitude,depth_km,magnitude; optional magnitude_type,status,place. Use ISO 8601 timezone-offset timestamps; latitude/longitude in degrees, depth in km. No sample events in templates.
2. Optional authorized HTTPS adapter: only in an access-controlled private deployment, set TECTONIC_PRIVATE_CATALOG_ENABLED=1, NCS_AUTHORIZED_CATALOG_URL, NCS_AUTHORIZED_TOKEN in the server environment. Server operator must arrange authorized endpoint returning this normalized CSV. Never enable in a public app or commit secrets. This is a generic bearer-token connector, not the official NCS API or verified NCS authentication. No credentials in URL, no redirects. Access control must be supplied by the deployment operator; the code does not implement user authentication.
3. Karnataka: https://sujala3lri.karnataka.gov.in/ — spatial data portal describes district/taluk boundary downloads. Obtain current approved district KML or shapefile. Verify edition, district names, permissions. If shapefile, convert in QGIS to EPSG:4326 RFC 7946 GeoJSON. Page 351 imports GeoJSON or plain UTF-8 KML, audit actual field selection against 31 district references; no official district polygon data is bundled.
4. GSI: https://bhukosh.gsi.gov.in/Bhukosh/Public and https://data.gov.in/catalog/bhukosh — obtain relevant authorized fault line and geological unit polygon datasets. Page 352 imports separate layers. Assign source and date; verify geometry/CRS/license externally. PB2002 remains global model lines, not local faults.
5. Page 353 selects reported epicentres inside imported polygon. Holes excluded; shared edge and overlapping district matches flagged separately. If no polygon, labeled HQ radius, not district membership. Assumes valid regional WGS84 topology; structural validation does not repair self-intersections, survey errors or stale boundaries. No nationwide political clipping. 15 MB per file, 10,000 features, 400,000 vertices. KML supports Point, LineString, Polygon and MultiGeometry flattened to features; does not resolve links or parse KMZ archives directly.
6. Page 354 uses EarthScope FDSN station metadata, https://service.iris.edu/fdsnws/station/docs/1/ . Metadata date coverage is not real-time telemetry. An authorized operator may import a heartbeat CSV with network,station,last_received_utc to assess recent/stale timestamps. No independent live station uptime is inferred.
7. Page 355 fetches USGS FDSN event detail and chooses a matching available ShakeMap MMI GeoJSON contour product from non-deleted products, sorted by preference and update time. See https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson_detail.php and https://ghsc.code-pages.usgs.gov/esi/shakemap/docs2020/manual4_0/ug_products.html . If no product or fetch fails, do not manufacture intensity. MMI is shaking intensity, not earthquake magnitude. Contours smoothed; not for loss modeling or engineering design.
8. Page 356 plays past records chronologically; each refresh may reset timeline/viewport. A five-minute active-session update is supported on page 359. Page 357 is approximate local surface projection of observed hypocentres along a 0–700 km transect. Optional recorded elevation profile CSV must use distance_km,elevation_m, increasing distance. Elevation and provider earthquake depth use separate panels; no inference of geological layering, actual subsurface lithology, or seismic velocity.
9. Page 358 exports imported geometry and timestamped event placemarks to KMZ. Check redistribution rights before sharing. Page 359 reports import state, source and count, SHA256 provenance for loaded files, and a live USGS regional view. Session uploads are temporary and not published or saved to GitHub. No official polygons or fault geometry included.

## Local standalone SPA and Google Earth Pro
The Google Earth package includes V1.0A model data and backend dependencies (standard library); no Streamlit required for local server. Extract into a folder, run:
    python scripts/serve_tectonic_v10b.py
Open http://127.0.0.1:8766/ in Edge. The SPA loads current regional USGS catalogue via JSON with 5-min refresh. It has layers, coordinate display, event selection, polygon and line hit tests, and timeline playback.
Optional local GIS, only with permission:
    python scripts/serve_tectonic_v10b.py --district "districts.geojson" --fault "faults.geojson" --geology "bedrock.geojson" --source-label "Agency, edition, authorized source"
Paths are local operator arguments, never remote HTTP inputs. Open google_earth/tectonic_v10b/live_timeline_network.kml in Google Earth Pro; server responds to /live_timeline.kml every 300 s. Historic event KML has TimeStamp; Google Earth can apply own time slider. A fixed NCS reference KMZ is included separately. On provider failure, endpoint returns HTTP 503, and Google Earth may retain old layer. This service binds localhost; Streamlit Cloud is not the public server for your local Google Earth client. For remote distribution use an access-controlled dedicated HTTPS service and proper data permissions.
The standalone map is a local SPA; it focuses on interaction/playback and imported geometry. The full catalogue/analysis tools are in Streamlit page 350–359.

# SEISMIC-V1.0L — Regional seismic and geological digital twin

Additive release over V1.0K. Not seismic prediction, an operational warning system, local geological survey, or source classifier. Existing V1.0I pages 250–261 are not included.

## Installation (existing Global Earth Digital Twin)
Merge the extracted upgrade patch into the root of global-earth-streamlit-naren (use cumulative ZIP if earlier seismic files are missing). Keep other scientific applications, secrets and requirements.
- pages/282–291: ten page scripts.
- live_engine/seismic_v10l/: terrain, research, graphics, UI, KML modules.
- data/seismic_v10l/fixtures/: actual NOAA model CSV, JSON provenance and synthetic GNSS CSV.
- google_earth/seismic_v10l/: KMZ/KML.
- scripts/, tests/, docs/: supporting code.
- Merge requirements-seismic-v10l.txt into root requirements.txt; do not replace existing dependencies.
- Optional: copy docs/app_v10l.py to root app.py after backing up your existing file. It discovers all valid page scripts, keeps the grouped navigation and adds seismic range 157–291. If installing old cumulative files, rename pages/239_STA_LTA_Event_Detection.py to pages/239_Advanced_STA_LTA_Event_Detection.py and remove the old name (otherwise legacy Streamlit discovery may reject a duplicate inferred path with page 181, before app.py runs). Check all other duplicate inferred page paths in your repository. No duplicate 239 file should remain.
- Reboot deployed Streamlit if necessary after commit. Select Earthquake & Seismic Monitoring.
- Do not commit private station data or secrets. Authorized CSV use is for an access-controlled deployment.

## Scientific sources and limitations
NOAA NCEI ETOPO 2022 60 arc-second grid subset from NOAA ERDDAP, stride 3 per dimension, 81 × 101 cells, 0.05° spacing (~5–6 km). Domain sample centres about 11.508–15.508° N, 73.508–78.508° E; units metres positive up (negative = bathymetry), EGM2008 vertical reference. The archive is a terrain model, not an earthquake observation or real-time terrain update. No fine-scale engineering interpretation. Exact query, recorded retrieval and SHA-256 in terrain_provenance.json. NOAA citation https://doi.org/10.25921/fd45-gt74 ; dataset https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_60s.html . CC0 according to provider, attribution requested; not for navigation.
Regional geological education: https://www.gsi.gov.in/ ; https://www.geosocindia.org/ ; https://whc.unesco.org/en/list/1342/ . No local lithology/fault polygons or measured Moho model. Illustrative thickness selectable 20–60 km is not a geological estimate.
PB2002 published broad model (https://doi.org/10.1029/2001GC000252), inherited attribution/license in data/seismic/assets/. Natural Earth coastline attribution in data/seismic_v10d/assets/.
Historical earthquake catalogue: inherited V1.0K USGS query 2015-01-01 through 2025-12-31 00:00 UTC; 8–19°N / 72–81°E; eight reported records. Detection coverage and depth/magnitude estimates vary. No recurrence, risk or classification inference. The user-supplied M4.0 Dakshina Kannada report is not independently verified here.
Historical ANMO waveform (EarthScope, 1 Jan 2025) not Karnataka or the reported recent event. Raw sample descriptors only, no calibration, response removal, PGA/PGV or magnitude conversion.
GNSS ENU demonstration is synthetic (45 epochs). Authorized CSV exact header time_utc,east_mm,north_mm,up_mm; timezone-aware timestamps, mm components already defined in a common station/reference frame, at least two unique epochs, max 10,000 rows and 1 MB. Sort UTC; report relative change to earliest epoch. No frame conversion, uncertainty, detrending or actual deformation claim. Real station coordinates, time series and metadata pending. Reference https://www.earthscope.org/.
Existing V1.0K live USGS workflow remains unchanged; no new automatic retrieval of static terrain or GNSS.

## Google Earth Pro
Open google_earth/seismic_v10l/terrain_overlay.kmz (raster; colors match Streamlit relief) and regional_historical_depths.kml (surface placemarks with catalogue depths in description, no fake below-surface positions). Desktop UI was not tested. Rebuild with python -m scripts.export_seismic_v10l. Do not upload private station data or create network links to private data.

## Verification
python -m pip install -r requirements-seismic-v10l.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10l_pages
Compiled source and AppTest are not validation of scientific interpretations or guarantee of cloud deployment.

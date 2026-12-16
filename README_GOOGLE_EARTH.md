# Google Earth Pro standalone guide
1. Open examples/noaa_kmz/wind.kmz, temperature.kmz and wave.kmz in Google Earth Pro (File > Open). These three files contain REAL NOAA gridded model data valid 2026-12-14 00 UTC, not current observations. Turn off other layers to avoid overlapping legends.
2. examples/synthetic_kmz contains clearly synthetic PM examples. They are NOT provider data. Obtain CAMS GRIB with your ADS account as described in README.md and export real PM layers.
3. To acquire/export new data from the CLI, install requirements-engine.txt in a Python 3.12 virtualenv (WSL/Linux recommended). Run:
   python -m live_b.cli fetch-noaa --cycle auto --resolution 1
   python -m live_b.cli export --out exports/noaa
4. To reproduce from network-independent source files:
   python -m live_b.cli import-grib examples/source_noaa/atmos.grib2 --product atmos
   python -m live_b.cli import-grib examples/source_noaa/wave.grib2 --product wave
   python -m live_b.cli export
5. For dynamic refresh, publish those validated exports to an approved public HTTPS server and run:
   python -m live_b.cli networklink https://YOUR-HOST/kml/wind.kmz --out wind_live.kml --interval 1800
   Open wind_live.kml in Google Earth Pro.
6. Unit test: python -m unittest discover -s tests -v. No browser or desktop rendering validation was performed in the build. See verification_engine.txt; 38/38 engine tests passed, with two additional Streamlit tests in the separate Streamlit package.

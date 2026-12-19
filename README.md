# Global Earth Digital Twin reference code

Companion to the complete engineering manual. This is a new starter branch, not an integrated copy of the deployed GitHub repo. Back up existing app.py; merge requirements-live.txt into the existing requirements.txt. Place root modules at root, pages in pages/, scripts in scripts/, and the optional workflow under .github/workflows/. Use Python 3.11 in a fresh environment.

    python -m pip install -r requirements-live.txt
    python -m unittest test_live_reference -v
    python -m streamlit run app.py

Pages 01, 02, and 19 provide educational static/KML examples. Page 22 queries weather/marine/air model points, page 23 accepts a regular wind grid and animates particles in Canvas 2D, pages 24-27 query specific model point fields, and page 34 accepts a normalized scalar grid and exports a raster KMZ. Default grids are synthetic and labeled. A simple optional Cesium ellipsoid test is in cesium_optional.html. No live data adapters for automated bulk download have been verified. Before using public model services, confirm terms, attribution, usage caps, actual responses and units. The workflow publishes only a diagnostic artifact; it does not publish a public web endpoint.

To make example JSON fixtures:
    python -c "import json; from grid_tools import make_demo; print(json.dumps(make_demo()))" > wind_demo.json
    python -c "import json; from scalar_grid_tools import scalar_demo; print(json.dumps(scalar_demo()))" > scalar_demo.json

The wind NetCDF converter needs xarray and a suitable NetCDF engine. Prepare a single valid-time, level-selected regular global east/north wind slice beforehand. It is not an automatic downloader.

Ten offline tests passed in the build environment; actual API response, Streamlit browser, Cesium/WebGL and Google Earth Pro rendering remain untested. The app is for education/research, not operational hazard warnings. Original archived packages and reports are documented in the PDF, not merged in this ZIP.

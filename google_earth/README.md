Google Earth Pro LIVE-V1.4
Open available root live_*.kmz as historical NOAA model overlays (2026-12-14 00 UTC). Empty live CAMS KML status files have no valid real grid yet. Open demo/demo_*.kmz for explicitly labeled synthetic atmospheric-composition test patterns. They are NOT CAMS observations or forecast output.

After setting up authorized ADS credentials, from package root:
python -m live_engine.update_scheduler fetch-cams-latest data/raw/cams/latest.grib
python -m live_engine.update_scheduler validate
python -m live_engine.update_scheduler export
See root README for credential setup and public attribution. Seven new CAMS layers then generate real overlays if the provider request succeeds. NetworkLinks refer to same-directory files; no direct data downloading by Google Earth Pro. Earth Pro GUI was not tested.

Global ocean extension: marine_demo/demo_ocean_*.kmz contains 16 synthetic, labeled test overlays, not real ocean data. Root live_ocean_*.kml status files remain empty until authorized acquisition. After authentication and a successful fetch:
python -m pip install -r requirements-marine.txt
copernicusmarine login
python -m live_engine.update_scheduler fetch-marine-latest data/raw/marine
python -m live_engine.update_scheduler validate
python -m live_engine.update_scheduler export
Open the resulting live_ocean_*.kmz. For dynamic refresh, host the generated KML and KMZ together on trusted HTTPS and add network_links.kml. Marine current arrows are snapshot direction toward flow; particle animation is in the Canvas viewer rather than Google Earth. See root README for dataset attribution and caveats.

Temporal overlay extension: see google_earth/timeline_examples for two-frame real NOAA wind/temperature archives and labeled synthetic wind/wave/ocean archives. File > Open the KMZ, then use the Google Earth time slider. Each frame has TimeSpan hemispheric raster overlays and a timestamped legend. No in-Google-Earth particle animation.

LIVE-V1.5: hydro_archived/hydro_precip_rate.kmz is real archived NOAA (2026-12-14 00 UTC); hydro_demo KMZ and demo_basins KML are explicitly synthetic. Open individual overlays or network_links.kml. Source times and periods preserved; no inferred flood prediction.

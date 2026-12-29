# COASTAL-V1.0R — Regional weather and circulation digital twin
12 new modules CH184–195 with 12 pages 584–595. Cumulative Q + R = 411 scientific page scripts, 226 coastal program pages. This release does not replace independent prior scientific datasets. Verify your repository backup before merging.
## Installation
Repository: https://github.com/gdnaren14/global-earth-streamlit-naren/
Use the smaller Upgrade Patch if Q is already installed; the larger cumulative package includes previous supplied releases through Q, not unexamined independent GitHub edits.
Extract the ZIP, merge its contents into existing repository root, not a nested ZIP or release directory:
- app.py at root (merge any custom changes before replacing); existing requirements.txt retained, includes numpy, pandas, Matplotlib, Streamlit
- pages/584...595 ; live_engine/coastal_v10r/ including particles.html
- data/coastal_v10r/archive/ and README_DATA.md; google_earth/coastal_v10r/
- scripts/update_coastal_v10r.py; tests/test_coastal_v10r.py and test_coastal_v10r_particles.js
- requirements-coastal-v10r.txt ; .github/workflows/update_coastal_v10r.yml and docs
No extra root dependencies needed for page rendering beyond existing Streamlit, numpy, pandas, matplotlib; optional updater requires rasterio, netCDF4, shapely from standalone requirements. Use Python 3.11 for local/new cloud deployment.
On Streamlit Community Cloud ensure main script is app.py. New sidebar group: **Indian Ocean Dynamic Weather & Circulation**. Load 584–595; source/valid time always shown. Wind/current pages use HTML Canvas particles with play/pause/reset and speed, independent of WebGL; static CPU map fallback. Wave, precipitation, and forecast selectors distinguish forecast leads. Current grid is sparse and geographic rectangular windows are not official basin boundaries. Atmospheric fields include land. Refer to archive data README for all scientific caveats.
## Dynamic operation
Open https://github.com/gdnaren14/global-earth-streamlit-naren/actions > Update Indian Ocean weather and circulation > Run workflow > main. Daily target 05:15 UTC (10:45 IST), subject to provider delays and GitHub scheduling. Workflow requests contents:write; check Settings > Actions > General and branch protection; protected branch may require PR flow.
- NOAA GFS/GFSwave: attempts newest completed 00 UTC cycle including f048; each validated model dataset promoted independently to latest, previous model retained when acquisition fails. Forecast validity timestamp shown; no stale forecast presented as live observations.
- IBTrACS NI: refresh archive; never implies active warnings. See official IMD RSMC bulletins for alerts.
- Open-Meteo current: the default job retains bundled data. Free endpoint non-commercial only; if your usage qualifies under https://open-meteo.com/en/terms, set repository Actions variable OPEN_METEO_ENABLED = true (Settings > Secrets and variables > Actions > Variables > New repository variable). For commercial use obtain proper provider license/key and adapt endpoint first. No paid API claim.
- NOAA 1991–2020 seasonal monsoon climatology remains a static scientific reference.
- All current refreshed payloads are written to data/coastal_v10r/latest/. Status in data/coastal_v10r/refresh_status.json. Invalid/older snapshots not promoted. Fresh snapshots replace same key rather than growing daily unbounded.
Local PowerShell (repository root):
```
python -m pip install -r requirements-coastal-v10r.txt
# Optional noncommercial opt-in:
# $env:OPEN_METEO_ENABLED="true"
python scripts/update_coastal_v10r.py
python -m unittest discover -s tests -p test_coastal_v10r.py
node tests/test_coastal_v10r_particles.js
streamlit run app.py
```
## Google Earth Pro
Extract package and open google_earth/coastal_v10r/local_index.kml with all 32 KMZs in same folder. Open link list, initially hidden, select layer(s). Regional wind arrows at 10m f000/f024/f048, current arrows first valid time, wave height f000/f024/f048 for IO/Arabian Sea, swell and period f000, rainfall accumulations IO and Bay, pressure IO-adjacent seas f000, archived cyclone tracks since 2022 (Streamlit full 1980+), and both 850 hPa monsoon climatologies. KML arrows are visually scaled not trajectories. Weather KMZ sampled every 1 or 1.5°, native data 0.25°, except currents and monsoon as source sample; archived track segments preserve source point times. No animation of particles in Google Earth; static dated arrow layers and future-valid forecast timestamps; Google Earth time slider may need broad interval. live_network.kml refreshes published raw GitHub main files hourly; the links do not fetch NOAA directly and cannot work until repository files published/accessible. For private repo use offline local index or appropriate accessible storage.
## Validation limits
Scientific research/development application, not a calibrated operational cyclone, ship routing or flood-warning system. Models, historic records and provisional tracks labelled. No current instruments or cyclone warnings manufactured. Local UI and numerical verification, provider acquisition tests and structural KML validation only; actual Cloud deployment and Google Earth Pro launch remain user-side.

# SPACE-RAD-V1.0C — NASA OMNI2 solar wind and interplanetary magnetic field
Additive patch to global-earth-streamlit-naren; no replacement of app.py or existing requirements.txt.

## Provider
- NASA Space Physics Data Facility OMNIWeb: https://omniweb.gsfc.nasa.gov/
- Hourly low-resolution dataset documentation: https://omniweb.gsfc.nasa.gov/html/ow_data.html
- Public annual files: https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/
- https://spdf.gsfc.nasa.gov/pub/000_readme.htm

NASA OMNI2 is an aggregated hourly near-Earth archive. Upstream solar wind is time shifted to expected magnetosphere arrival where appropriate before averaging. It contains plasma, IMF and geomagnetic activity indices from several sources. It is not continuous real-time satellite telemetry, an Earth surface map, atmospheric wind, nuclear leakage, or absorbed radiation dose. Dst and AE can be provisional/quick-look. Actual file format for the two verified datasets is 55 words per record; the loader accepts the same 55-word base plus 1 or 2 optional trailing fields, which are ignored. It parses 29 source fields and 4 derived fields. Kp is the provider's encoded 3-hour index repeated in hourly records; Kp ×10 is retained and /10 is displayed as tenths, not new hourly Kp measurements. Cartesian GSE velocity is computed from OMNI flow speed and angles using the documented signs. No interpolation of missing scalar or vector fields.

## Installation
1. Extract the outer source ZIP and merge all directories into existing repository root. Keep data/space_radiation/omni/historical/omni2_2024.zip and omni2_2026.zip as ZIP files.
2. Append missing dependencies from requirements-omni.txt to your existing root requirements.txt (resolve any existing constraints). No new app.py is supplied. matplotlib is only needed for rebuilding KMZ chart images locally.
3. Insert the following entry into the existing st.navigation dictionary in app.py. Add the preceding comma if needed. Do not create another navigation call or duplicate page IDs.
```python
    "NASA OMNI Space Weather": [
        st.Page("pages/149_NASA_OMNI.py", title="NASA OMNI Explorer"),
        st.Page("pages/150_OMNI_Solar_Wind.py", title="Solar Wind"),
        st.Page("pages/151_OMNI_Magnetic_Field.py", title="Interplanetary Magnetic Field"),
        st.Page("pages/152_OMNI_Plasma.py", title="Solar Wind Plasma"),
        st.Page("pages/153_OMNI_Geomagnetic_Indices.py", title="Geomagnetic Indices"),
        st.Page("pages/154_OMNI_Data_Status.py", title="OMNI Data Status"),
    ],
```
4. Commit changes, reboot Streamlit if needed, open NASA OMNI Space Weather.
5. Installed archive works offline; switch to Fetch NASA annual archive for provider download. Select 2024 and May 9–13 to inspect the historical event, or select 2026 and a covered date. Parameters with missing values are omitted from choices and gaps are preserved as null. Choose the UTC date range and parameters. CSV download contains all parsed and derived fields for selected dates.

## Bundled data and validation
| Year | Source hourly slots | Hours with one or more parsed scientific fields | Fill-only slots |
|---|---:|---:|---:|
| 2024 | 8784 | 8784 | 0 |
| 2026 | 8760 | 8376 | 384 |
| Total | 17544 | 17160 | 384 |

Valid hours are not counts of simultaneous complete observations. For 2024, speed and proton density have 8581 valid hours and GSM Bz has 8752. For 2026, speed and density have 7683 valid hours, last available 2026-12-01T01:00Z; GSM Bz has 7449 valid hours, last 2026-11-21T01:00Z; Kp has 8352 valid rows through 2026-12-14T23:00Z; Dst has 8372 through 2026-12-15T19:00Z. Dates refer to start of hour and actual downloaded files, not the end of placeholder-filled annual file. Each ZIP contains original ASCII source and its SHA-256, retrieval UTC, units and per-field coverage manifest. Metadata is recomputed and checked on every uncached archive read. NASA archive data may be revised later.

Scientific scope: solar wind speed (km/s), GSE velocity components derived from flow angles, proton density (cm^-3), temperature (K), flow pressure (nPa), scalar and vector magnetic magnitude (nT), IMF GSE and GSM components (nT), OMNI electric field (mV/m), beta, Mach numbers, alpha/proton ratio, Kp, Dst, AE, ap, AL, AU, F10.7. Do not interpret these as ground radiation levels or local weather.

## Dynamic updates
The workflow .github/workflows/update_omni_archive.yml runs Mondays at 08:19 UTC or on demand. GitHub Actions > Refresh NASA OMNI2 archive > Run workflow. Optional year (blank = current UTC year). It fetches a single public annual file; there is no API key. The validated result is saved to data/space_radiation/omni/refreshed/omni2_YYYY.zip. Identical source hash in an existing refreshed archive skips replacement; malformed/empty results do not replace the last good file. The source file itself may change infrequently; workflow frequency does not imply new observations. Write permissions and branch protection must permit workflow commits; workflow has not been run on GitHub. Select refreshed archive in Streamlit UI. The user's existing update workflows are not changed.

Local example (run from repository root):
```sh
python scripts/update_omni_archive.py --year 2026
python -m unittest discover -s tests -p "test_omni_v1c.py" -v
python scripts/smoke_test_omni_pages.py
```

## Google Earth Pro
The standalone Google Earth ZIP contains self-contained KMZ files. Open using File > Open. These are **screen-only scientific charts**. OMNI measurements are not geographic points or a global gridded field; no fake locations, Earth overlays or global heatmaps were generated. May 9–13 2024 and Nov 14–21 2026 are different historical intervals. Turn off one overlay before enabling another. Regenerate a selected historical or refreshed archive interval:
```sh
pip install matplotlib
python scripts/export_omni_google_earth.py --archive data/space_radiation/omni/historical/omni2_2024.zip --start 2024-05-09 --end 2024-05-13 --output google_earth/space_radiation/omni/my_omni_chart.kmz
```
Use the refreshed path in --archive after a new download.

## Verification
29 engine unit-test cases passed; six Streamlit page startup smoke tests and all five explorer-page switches from 2024 to 2026 passed. Original NASA annual archives retrieved and parsed; a real local refresh of the 2026 archive through the update script also passed and its data hash was verified. The initial high-resolution monthly paths returned 404; this release intentionally supports hourly OMNI2 only, not HRO 1/5-minute data. KML and KMZ XML/archive integrity checked. Actual GitHub deployment and desktop Google Earth rendering not tested. This is a standalone patch; verify that page IDs do not collide with other changes in your actual repository.

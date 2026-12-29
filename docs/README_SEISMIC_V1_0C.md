# SEISMIC-V1.0C | regional ground shaking and earthquake engineering research
Cumulative source package preserves the saved V1.0B ZIP byte-for-byte, including all pages 157–177. New pages are 178–189. Merge into repository root. Do not overwrite your existing app.py. Register pages 157–189 using docs/navigation_seismic_v10c.py; merge requirements-seismic-v10c.txt into your existing requirements.txt. No new API key required for USGS.

## Scientific tools and validation assumptions
- 178: synchronized ENU acceleration in m/s²; one common uniformly sampled time base. Component peaks and *simultaneous* horizontal/three-axis vector norms.
- 179: one-sided FFT peak-amplitude spectrum, DC removed, Hann or rectangular window. Coherent gain normalization, frequency bin leakage remains.
- 180: Welch PSD, Hann/50% overlap and constant detrend, SI squared acceleration per Hz.
- 181: trailing-window STA/LTA of squared acceleration with hysteresis; output candidate local triggers only. No event classification.
- 182: single-component Arias intensity π/(2g) ∫a² dt, g=9.80665 m/s²; cumulative trapezoidal integration.
- 183: D5–95 from interpolated cumulative Arias thresholds. Undefined for zero signal energy.
- 184: linear base-excited SDOF response, zero initial conditions and piecewise-linear forcing using SciPy lsim; peak relative displacement, PSV, PSA and absolute acceleration over record only; include a sufficient quiet tail. Not an IS 1893 analysis, building capacity assessment or design spectrum.
- 185: experimental high-pass filtered double integration; baseline correction and cutoff dependence; not permanent ground displacement.
- 186: preferred non-deleted USGS ShakeMap product, product timestamp and source. Bounded XML/ZIP parsing, preserve PGA (%g), PGV (cm/s), MMI (intensity), export sampled nodes only. No product means no shaking inferred. Bundled genuine historical California event (nc21350824), NOT Karnataka. User enters a USGS event ID for a new query.
- 187: calibrated discrete station peaks CSV; same event, time window and component required; no spatial interpolation, no site-safety decisions. Synthetic map clearly labeled.
- 188: fixed arrival-time window, distinct station IDs with bounded pairwise distances; same phase. Heuristic only, not travel-time association or earthquake location.
- 189: immutable archived V1.0B source snapshots loaded into SQLite. Download archived SQLite, filtered CSV or KML. Separate source identity, no cross-provider counting. Not complete history; page 176 supports new historical catalogue queries.

## Run/check
```
python -m pip install -r requirements-seismic-v10c.txt
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10c_pages
streamlit run app.py
```
Or standalone test: `python -m streamlit run pages/178_Three_Axis_Seismometer.py`.

The USGS event-specific grid request is intentionally manual, not an alert feed:
```
python -m scripts.fetch_shakemap_v10c nc21350824
```
Previous V1.0A and V1.0B scheduled catalogue workflows are unchanged. New shaking outputs must never be treated as site measurements without actual calibrated station records.
Google Earth Pro: open KML layers in google_earth/seismic_v10c (actual historical USGS sampled grid, separate synthetic station data). Custom KML can be downloaded from pages 186/187/189.

## Sources
USGS ShakeMap disclaimer: https://earthquake.usgs.gov/data/shakemap/disclaimer.php
USGS format guide: https://earthquake.usgs.gov/product/shakemap/us1000g4v6/us/1539198663930/about_formats.html
USGS example event: https://earthquake.usgs.gov/earthquakes/eventpage/nc21350824/shakemap
Historical example grid and retrieval provenance: data/seismic_v10c/snapshots/historical_shakemap_metadata.json
SciPy: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html
SciPy lsim: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.lsim.html

Synthetic files in fixtures/ are illustrative, not real Karnataka data. No inference from epicentre magnitude to local measured PGA/PGV. No verified KSNDMC feed, GNSS live station or local ShakeMap claimed. Human review and validated instrument processing required.

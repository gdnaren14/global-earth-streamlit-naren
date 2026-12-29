# SEISMIC-V1.0H — Earthquake signal research and arrival candidate analysis
Cumulative add-on to V1.0G. No V1.0F API, storage or credential changes. Research only, not a real-time alert, an official magnitude estimator or an earthquake prediction system.

## Installation
Extract into repository root. Merge live_engine/seismic_v10h, pages 238–249, data/seismic_v10h/fixtures, scripts, tests, docs and google_earth/seismic_v10h. Keep app.py, earlier pages, secrets and requirements. Merge requirements-seismic-v10h.txt into requirements.txt; no new packages over V1.0G. Use existing seismic page registration 157–249 in app.py (docs/navigation_seismic_v10h.py), retain other sections and only one st.navigation call. Commit GitHub, allow Streamlit deployment, reboot if needed. No new workflow or external server needed for demo.

## Data source
Bundled fixture includes five synthetic station waveforms (100 Hz, 45 s, 4500 samples per station), fictional P and S wavelet arrivals, and one unrelated historical ANMO trace inherited from prior releases in counts. Locations Chikkamagaluru, Hassan, Sakleshpur, Mudigere and Belur are illustrative town centres; the source is fictitious. Reference 2025-01-01 UTC, not current ground motion. Actual event catalogue is bundled independent prior USGS regional archive. No new provider query conducted.
Optional Configured remote gateway (V1.0F) reads latest authorized snapshot via SEISMIC_GATEWAY_URL and SEISMIC_READ_TOKEN. Restrict app to authorized viewers; read token grants all registry records. HTTPS external or local loopback for development. No background collector or physical instrument in this add-on. Page filename 238 retains roadmap label Real Time, but implementation is **snapshot filtering**, no persistent state across updates. Refresh manually. Page 249 restricts remote mode to single-waveform diagnostics; no automatic event association/location/magnitude.
 
## Pages and scientific methods
* 238 — fourth-order Butterworth bandpass via second-order sections, causal filter with initial condition estimated from first sample each contiguous run; optional forward/backward zero phase explicitly offline. Cutoffs below Nyquist; resets across gaps. Short runs excluded when required, no interpolation, no calibration. Causal onset distortion/delay possible.
* 239 — causal STA/LTA energy ratio based on trailing means including STA in LTA, separate on/off thresholds, initial LTA samples warm-up, each contiguous run independent. Triggers are candidates, not earthquake classifications. Noise/artifacts may trigger; false positives and misses not field-characterized. Candidate list bounded to 1000, total count shown.
* 240–241 — guided P/S candidate: preceding contiguous baseline median and scaled MAD, then causal trailing RMS above chosen threshold during selected window. Window must be reviewed by operator; method estimates amplitude onset only, does not distinguish P from S. Synthetic defaults use KNOWN ground truth to choose search window, not blind picks. No automatic phase labelling for independent data. Timestamp precision limited by sampling and algorithm.
* 242 — synthetic-only cross-station P/S comparison and truth/pick offsets. Separately distribute reviewed input CSV format: station_id,lat,lon,phase,pick_utc,uncertainty_s; uncertainty is declared, not inferred from signal; explicit timezone needed.
* 243 — straight ray time sqrt(horizontal_distance^2 + depth^2)/velocity, flat local fixed-depth approximation, P velocity must exceed S; default 6.0 and 3.5 km/s are illustrative, not measured local velocities. Distance 0–300 km, depth 0–50km.
* 244 — weighted multi-start nonlinear least squares, unknown east/north/origin, fixed depth and homogeneous P/S velocities; local equirectangular coordinates about centroid. Four distinct P-pick locations and two-dimensional station geometry required, 4–100 picks, max station radius 125 km, local fit bounded +/-125 km. Reports residual, weighted Jacobian condition, boundary and multi-start ambiguity. These are diagnostics, not calibrated confidence/uncertainty. Synthetic case known parameters match generating model; small error not representative of field performance. Optional uploaded reviewed CSV requires operator authorization and acknowledgement; no KML for user uploads and no event identity verification. 
* 245 — local magnitude arithmetic ML=log10(A/A0)+C; A and A0 same distance and same calibrated Wood–Anderson trace amplitude convention (mm), declared station correction C. Reference A0 must come from appropriate regional attenuation calibration. Default numbers are illustrative. No conversion from acceleration/raw counts, no actual region-specific calibration and no official ML or Richter reading.
* 246 — mean-removed Hann-window one-sided amplitude FFT, coherent-gain scaling, DC/Nyquist handled separately; reports frequency bin spacing and excluded sample count, longest contiguous segment only; counts remain counts. No interpolation or calibrated classification.
* 247 — Hann-window STFT/spectrogram, 75% overlap, longest contiguous segment, density displayed relative to segment max in dB, all-zero segment floored. No absolute calibration.
* 248 — independent bundled USGS catalogue, descriptive spatial/time filtering using great-circle distance and UTC. Reported magnitude types preserved, no matching inferred from proximity; zero results not proof of absence. Not current feed.
* 249 — read-only processing of selected snapshot; separate synthetic fit only in bundled mode. No actual location computation in remote console.

## Google Earth Pro
Open google_earth/seismic_v10h/synthetic_research_epicenter.kml in desktop app. Input and fitted points are synthetic, 5 illustrative station locations. Page 244 allows export only for synthetic fixture model. No actual hazard or station positions asserted, no waveform, secrets or user CSV in KML. Desktop rendering pending.
 
## Local test commands
```powershell
python -m pip install -r requirements-seismic-v10h.txt
python -m scripts.build_seismic_v10h_demo
python -m unittest discover -s tests -v
python -m scripts.check_seismic_v10h_pages
python -m scripts.check_seismic_v10h_loopback
```
Demo builder rewrites only generated fixtures. Loopback uses temporary local gateway, independently verifies readback and filter/trigger equality, remote UI pages 238 and 249. No external live provider, live station instrument, actual P/S calibration, operational earthquake detection, production HTTPS deployment tested.
 
## References
USGS observed/modelled travel-time tables: https://www.usgs.gov/programs/earthquake-hazards/earthquake-travel-times
SciPy SOS Butterworth: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html
SciPy causal SOS: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html
SciPy spectrogram: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.spectrogram.html
Local magnitude calibration convention: https://ncedc.org/pub/annual_report/AR06_07a.pdf (regional calibration required)

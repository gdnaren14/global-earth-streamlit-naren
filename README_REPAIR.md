# LIVE-V1.7 Satellite Orbit import repair
Target: gdnaren14/global-earth-streamlit-naren.
Extract this small ZIP. Merge live_engine/ and pages/ into the GitHub repository ROOT (not into data/ or google_earth/). All Python sources are identical to the V1.7 consolidated release.
Start with all nine satellite_*.py files. The shared _core and catalogue files are supplied to fill missing dependencies; back up and compare existing versions before replacing them. Do not truncate app.py or requirements.txt. Keep the rest of your application and data.
Merge (do not replace) the following entries into the root requirements.txt:
streamlit>=1.37,<2
numpy>=1.26,<3
Pillow>=10,<14
plotly>=5,<8
skyfield>=1.49,<2
For historical imagery use the complete V1.7 data/satellite/archived tree; no imagery is included in this repair.
Commit, reboot Streamlit and test page 89. If it still fails, read Manage app > Logs and copy the last ModuleNotFoundError: No module named ... line.
Validation: source syntax and ZIP integrity verified. Previous full V1.7 release tested the sources. The current environment lacks Streamlit, so no fresh runtime test or deployment is claimed.

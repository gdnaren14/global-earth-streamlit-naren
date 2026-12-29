# Replace the earlier seismic_pages registration block; don't add a competing copy.
# In root app.py, after 'import streamlit as st' and 'from pathlib import Path':
BASE = Path(__file__).resolve().parent
seismic_pages = []
for path in sorted((BASE / "pages").glob("*.py")):
    prefix, separator, name = path.stem.partition("_")
    if prefix.isdigit() and separator and 157 <= int(prefix) <= 201 and path.stat().st_size > 0:
        seismic_pages.append(st.Page(str(path.relative_to(BASE)), title=name.replace("_", " ")))
# Keep this key inside existing navigation dictionary:
# "Seismic Monitoring": seismic_pages,
# Keep your other page groups and only one navigation.run().

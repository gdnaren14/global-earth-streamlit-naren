# Merge this snippet into your existing app.py, BEFORE st.navigation(...).
# "groups" must be the dictionary containing your existing navigation groups.
# Do not replace your existing app.py or remove other pages.
from pathlib import Path
import streamlit as st
base = Path(__file__).resolve().parent
seismic_pages = [
    st.Page(str(p.relative_to(base)), title=p.stem.split("_",1)[1].replace("_"," "))
    for p in sorted((base / "pages").glob("*.py"))
    if p.stem.split("_",1)[0].isdigit() and 157 <= int(p.stem.split("_",1)[0]) <= 165
    and p.stat().st_size > 0
]
# Example after constructing your existing groups dictionary:
# if seismic_pages:
#     groups["Seismic Monitoring"] = seismic_pages
# navigation = st.navigation(groups)
# navigation.run()

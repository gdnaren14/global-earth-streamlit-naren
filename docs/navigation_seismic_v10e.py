# Replace earlier seismic_pages block in existing app.py; do not duplicate registrations.
from pathlib import Path
import streamlit as st
BASE=Path(__file__).resolve().parent
seismic_pages=[]
for p in sorted((BASE/"pages").glob("*.py")):
    num,sep,title=p.stem.partition("_")
    if num.isdigit() and sep and 157<=int(num)<=213 and p.stat().st_size:
        seismic_pages.append(st.Page(str(p.relative_to(BASE)),title=title.replace("_"," ")))
# Retain "Seismic Monitoring": seismic_pages in existing st.navigation dict.
# Preserve your other groups and a single navigation.run().

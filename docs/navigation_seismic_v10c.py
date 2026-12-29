# Insert before the existing st.navigation(...) call in root app.py.
# BASE should be Path(__file__).resolve().parent. Do not replace app.py.
seismic_pages=[]
for path in sorted((BASE/"pages").glob("*.py")):
    prefix=path.stem.split("_",1)[0]
    if prefix.isdigit() and 157<=int(prefix)<=189 and path.stat().st_size>0:
        seismic_pages.append(st.Page(str(path.relative_to(BASE)),
                          title=path.stem.split("_",1)[1].replace("_"," ")))
# Add "Seismic Monitoring": seismic_pages to YOUR existing navigation dictionary.

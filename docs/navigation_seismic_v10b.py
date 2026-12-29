# Add before existing st.navigation() call; assumes BASE = Path(__file__).resolve().parent.
# Include the full previous range if upgrading V1.0A with the cumulative package.
seismic_pages = []
for path in sorted((BASE / "pages").glob("*.py")):
    prefix = path.stem.split("_", 1)[0]
    if prefix.isdigit() and 157 <= int(prefix) <= 177 and path.stat().st_size > 0:
        seismic_pages.append(st.Page(str(path.relative_to(BASE)),
                         title=path.stem.split("_",1)[1].replace("_"," ")))
# Add "Seismic Monitoring": seismic_pages to the existing navigation dictionary.

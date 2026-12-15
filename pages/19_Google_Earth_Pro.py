from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
import io

import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Google Earth Pro",
    page_icon="🌐",
    layout="wide"
)

BASE = Path(__file__).resolve().parents[1]

NS = {
    "kml": "http://www.opengis.net/kml/2.2"
}

st.title("🌐 Google Earth Pro")

st.caption(
    "Global Earth Digital Twin - "
    "Scientific visualization file manager"
)

# ----------------------------------------
# Discover all scientific files
# ----------------------------------------

files = sorted(
    p for p in BASE.rglob("*")
    if p.is_file()
    and p.suffix.lower() in [".kml", ".kmz"]
)

kml_files = [
    p for p in files
    if p.suffix.lower() == ".kml"
]

kmz_files = [
    p for p in files
    if p.suffix.lower() == ".kmz"
]

total_size = sum(
    p.stat().st_size for p in files
)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total files", len(files))
c2.metric("KML files", len(kml_files))
c3.metric("KMZ files", len(kmz_files))

c4.metric(
    "Total size",
    f"{total_size / 1024:.2f} KB"
)

if not files:

    st.warning(
        "No KML or KMZ files found "
        "inside the repository."
    )

    st.info(
        "Extract and upload your scientific "
        "project packages to GitHub."
    )

    st.stop()

# ----------------------------------------
# Search and filter
# ----------------------------------------

search = st.sidebar.text_input(
    "Search scientific files"
)

file_type = st.sidebar.selectbox(
    "File type",
    ["All", "KML", "KMZ"]
)

filtered = []

for path in files:

    relative = str(
        path.relative_to(BASE)
    )

    if search.lower() not in relative.lower():
        continue

    if file_type != "All":

        if path.suffix.lower() != (
            "." + file_type.lower()
        ):
            continue

    filtered.append(path)

# ----------------------------------------
# File inventory
# ----------------------------------------

st.header("1. Scientific file inventory")

inventory = []

for path in filtered:

    inventory.append({
        "File": path.name,
        "Project": str(
            path.relative_to(BASE).parent
        ),
        "Type": path.suffix.upper()[1:],
        "Size KB": round(
            path.stat().st_size / 1024,
            2
        )
    })

st.dataframe(
    pd.DataFrame(inventory),
    use_container_width=True,
    hide_index=True
)

if not filtered:

    st.warning("No matching files.")
    st.stop()

# ----------------------------------------
# File selection
# ----------------------------------------

st.header("2. Select scientific model")

selected = st.selectbox(
    "Google Earth model",
    filtered,
    format_func=lambda p: str(
        p.relative_to(BASE)
    )
)

st.write(
    "File:",
    str(selected.relative_to(BASE))
)

st.write(
    "Size:",
    selected.stat().st_size,
    "bytes"
)

# ----------------------------------------
# KML structural inspection
# ----------------------------------------

def inspect_kml(path):

    if path.suffix.lower() == ".kmz":

        with zipfile.ZipFile(path) as archive:

            names = [
                n for n in archive.namelist()
                if n.lower().endswith(".kml")
            ]

            if not names:
                raise ValueError(
                    "No KML document inside KMZ"
                )

            name = (
                "doc.kml"
                if "doc.kml" in names
                else names[0]
            )

            data = archive.read(name)

    else:

        data = path.read_bytes()

    root = ET.fromstring(data)

    if root.tag != (
        "{http://www.opengis.net/kml/2.2}kml"
    ):

        raise ValueError(
            "Not a recognized KML 2.2 document"
        )

    statistics = {
        "Documents": len(
            root.findall(".//kml:Document", NS)
        ),
        "Folders": len(
            root.findall(".//kml:Folder", NS)
        ),
        "Placemarks": len(
            root.findall(".//kml:Placemark", NS)
        ),
        "Points": len(
            root.findall(".//kml:Point", NS)
        ),
        "LineStrings": len(
            root.findall(".//kml:LineString", NS)
        ),
        "Polygons": len(
            root.findall(".//kml:Polygon", NS)
        ),
        "Ground overlays": len(
            root.findall(".//kml:GroundOverlay", NS)
        ),
        "Time stamps": len(
            root.findall(".//kml:TimeStamp", NS)
        ),
        "Time spans": len(
            root.findall(".//kml:TimeSpan", NS)
        )
    }

    return statistics, data


st.header("3. KML structural inspection")

try:

    stats, raw_kml = inspect_kml(selected)

    st.success(
        "KML XML parsing successful"
    )

    st.dataframe(
        pd.DataFrame(
            list(stats.items()),
            columns=["Feature", "Count"]
        ),
        use_container_width=True,
        hide_index=True
    )

    with st.expander("View KML source"):

        st.code(
            raw_kml.decode(
                "utf-8",
                errors="replace"
            )[:50000],
            language="xml"
        )

except Exception as error:

    st.error(
        f"File inspection failed: {error}"
    )

# ----------------------------------------
# Individual file download
# ----------------------------------------

st.header("4. Download selected model")

mime = (
    "application/vnd.google-earth.kml+xml"
    if selected.suffix.lower() == ".kml"
    else "application/vnd.google-earth.kmz"
)

st.download_button(
    label=f"Download {selected.name}",
    data=selected.read_bytes(),
    file_name=selected.name,
    mime=mime
)

# ----------------------------------------
# Download all matching models
# ----------------------------------------

st.header("5. Download scientific model package")

if st.button("Prepare ZIP package"):

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer,
        "w",
        zipfile.ZIP_DEFLATED
    ) as archive:

        for path in filtered:

            archive.write(
                path,
                arcname=str(
                    path.relative_to(BASE)
                )
            )

    st.session_state["earth_zip"] = (
        buffer.getvalue()
    )

if "earth_zip" in st.session_state:

    st.download_button(
        "Download prepared ZIP package",
        data=st.session_state["earth_zip"],
        file_name="global_earth_models.zip",
        mime="application/zip"
    )

# ----------------------------------------
# Google Earth Pro instructions
# ----------------------------------------

st.header("6. Open in Google Earth Pro")

st.markdown("""
1. Download the required KML or KMZ file.
2. Open Google Earth Pro.
3. Press Ctrl + O.
4. Select the downloaded file.
5. Expand the model under Places.
6. Enable the required scientific layers.
7. Use the time slider if timestamps exist.
""")

st.link_button(
    "Google Earth Pro website",
    "https://www.google.com/earth/about/versions/"
)

with st.expander("Repository diagnostics"):

    st.write(
        "Repository root:",
        str(BASE)
    )

    for path in files:

        st.write(
            str(path.relative_to(BASE))
        )

st.caption(
    "XML parsing is a structural check, "
    "not full KML schema validation or "
    "scientific verification."
)

from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
import math

import streamlit as st
import plotly.graph_objects as go

st.set_page_config(
    page_title="Atmospheric Circulation",
    page_icon="🌍",
    layout="wide"
)

BASE = Path(__file__).resolve().parents[1]

NS = {
    "kml": "http://www.opengis.net/kml/2.2"
}

st.title("🌍 Global Atmospheric Circulation")

st.caption(
    "GEV V1.2 | Streamlit + Plotly + Google Earth Pro"
)

# ----------------------------------------
# Discover scientific visualization files
# ----------------------------------------

files = sorted(
    p for p in BASE.rglob("*")
    if p.is_file()
    and p.suffix.lower() in [".kml", ".kmz"]
)

if not files:
    st.error("No KML or KMZ files found.")
    st.info("Upload the extracted GEV_V1_2 files to GitHub.")
    st.stop()

selected_file = st.sidebar.selectbox(
    "Scientific model",
    files,
    format_func=lambda p: str(p.relative_to(BASE))
)

# ----------------------------------------
# Visualization controls
# ----------------------------------------

projection = st.sidebar.selectbox(
    "Map projection",
    [
        "orthographic",
        "natural earth",
        "equirectangular",
        "robinson",
        "mollweide"
    ]
)

latitude = st.sidebar.slider(
    "View latitude",
    -90, 90, 13
)

longitude = st.sidebar.slider(
    "View longitude",
    -180, 180, 78
)

line_width = st.sidebar.slider(
    "Line width",
    1, 6, 2
)

layers = st.sidebar.multiselect(
    "Circulation layers",
    [
        "Hadley",
        "Ferrel",
        "Polar",
        "Walker",
        "ITCZ",
        "Jet",
        "Other"
    ],
    default=[
        "Hadley",
        "Ferrel",
        "Polar",
        "Walker",
        "ITCZ",
        "Jet",
        "Other"
    ]
)

colors = {
    "Hadley": "#00E5FF",
    "Ferrel": "#FF9800",
    "Polar": "#BB86FC",
    "Walker": "#00FF88",
    "ITCZ": "#FFFF00",
    "Jet": "#FF3366",
    "Other": "#AABBCC"
}

# ----------------------------------------
# KML / KMZ parser
# ----------------------------------------

def load_kml(path):

    if path.suffix.lower() == ".kmz":

        with zipfile.ZipFile(path) as archive:

            names = [
                name for name in archive.namelist()
                if name.lower().endswith(".kml")
            ]

            if not names:
                raise ValueError("KMZ contains no KML file")

            name = (
                "doc.kml"
                if "doc.kml" in names
                else names[0]
            )

            return ET.fromstring(
                archive.read(name)
            )

    return ET.parse(path).getroot()


def classify(name):

    name = name.lower()

    for layer in colors:

        if layer.lower() in name:
            return layer

    return "Other"


def parse_coordinates(text):

    lats = []
    lons = []

    for point in text.split():

        values = point.split(",")

        if len(values) < 2:
            continue

        try:
            lon = float(values[0])
            lat = float(values[1])
        except ValueError:
            continue

        if not math.isfinite(lon):
            continue

        if not math.isfinite(lat):
            continue

        if not -90 <= lat <= 90:
            continue

        lon = (lon + 180) % 360 - 180

        # Prevent lines crossing the entire map
        # at the international date line.

        if lons and lons[-1] is not None:

            if abs(lon - lons[-1]) > 180:

                lons.append(None)
                lats.append(None)

        lons.append(lon)
        lats.append(lat)

    return lats, lons


try:
    root = load_kml(selected_file)

except Exception as error:
    st.error(f"Unable to load model: {error}")
    st.stop()

# ----------------------------------------
# Plotly visualization
# ----------------------------------------

fig = go.Figure()

count = 0
shown = set()

for placemark in root.findall(
    ".//kml:Placemark", NS
):

    name = placemark.findtext(
        "kml:name",
        default="Circulation",
        namespaces=NS
    )

    layer = classify(name)

    if layer not in layers:
        continue

    for line in placemark.findall(
        ".//kml:LineString", NS
    ):

        coordinates = line.findtext(
            "kml:coordinates",
            default="",
            namespaces=NS
        )

        lats, lons = parse_coordinates(
            coordinates
        )

        if len(lats) < 2:
            continue

        fig.add_trace(
            go.Scattergeo(
                lat=lats,
                lon=lons,
                mode="lines",
                name=layer,
                legendgroup=layer,
                showlegend=layer not in shown,
                text=name,
                hoverinfo="text",
                line=dict(
                    color=colors[layer],
                    width=line_width
                )
            )
        )

        shown.add(layer)
        count += 1

fig.update_geos(
    projection_type=projection,
    projection_rotation=dict(
        lat=latitude,
        lon=longitude
    ),
    showland=True,
    landcolor="#304A3B",
    showocean=True,
    oceancolor="#102C50",
    showcountries=True,
    countrycolor="#708090",
    showcoastlines=True,
    coastlinecolor="#90A4AE",
    showlakes=True,
    lakecolor="#102C50",
    lataxis_showgrid=True,
    lonaxis_showgrid=True,
    bgcolor="#081421"
)

fig.update_layout(
    height=750,
    paper_bgcolor="#081421",
    font_color="white",
    margin=dict(
        l=0, r=0, t=20, b=0
    ),
    legend=dict(
        orientation="h"
    )
)

c1, c2, c3 = st.columns(3)

c1.metric("Line features", count)
c2.metric("Selected layers", len(layers))
c3.metric("Available files", len(files))

st.plotly_chart(
    fig,
    use_container_width=True
)

if count == 0:
    st.warning(
        "No matching LineString features found."
    )

# ----------------------------------------
# Google Earth Pro downloads
# ----------------------------------------

st.subheader("Google Earth Pro")

st.download_button(
    "Download selected scientific model",
    data=selected_file.read_bytes(),
    file_name=selected_file.name,
    mime="application/octet-stream"
)

with st.expander("Scientific model information"):

    st.write(
        "Hadley: tropical atmospheric overturning."
    )

    st.write(
        "Ferrel: midlatitude circulation."
    )

    st.write(
        "Polar: high-latitude circulation."
    )

    st.write(
        "Walker: tropical zonal circulation."
    )

    st.write(
        "ITCZ: Intertropical Convergence Zone."
    )

    st.write(
        "Jet: upper-atmosphere wind bands."
    )

st.warning(
    "This is an idealized circulation model, "
    "not live atmospheric observations. "
    "Plotly displays horizontal projections "
    "without atmospheric altitude."
)

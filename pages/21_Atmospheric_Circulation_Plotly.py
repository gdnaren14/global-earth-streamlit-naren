from pathlib import Path
import xml.etree.ElementTree as ET
import streamlit as st
import plotly.graph_objects as go

st.set_page_config(
    page_title="Atmospheric Circulation",
    layout="wide"
)

BASE = Path(__file__).resolve().parents[1]

st.title("Global Atmospheric Circulation")

st.caption(
    "Plotly visualization - no WebGL required"
)

files = sorted(BASE.rglob("*.kml"))

if not files:
    st.error("No KML files found.")
    st.stop()

kml = st.selectbox(
    "Select scientific KML model",
    files,
    format_func=lambda p: str(
        p.relative_to(BASE)
    )
)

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
    "View latitude", -90, 90, 13
)

longitude = st.sidebar.slider(
    "View longitude", -180, 180, 78
)

ns = {
    "kml": "http://www.opengis.net/kml/2.2"
}

try:
    root = ET.parse(kml).getroot()
except ET.ParseError as error:
    st.error(str(error))
    st.stop()

fig = go.Figure()

colors = [
    "#00ffff",
    "#ff8800",
    "#00ff88",
    "#ffff00",
    "#ff4488",
    "#4488ff"
]

count = 0

for placemark in root.findall(
    ".//kml:Placemark", ns
):

    name = placemark.findtext(
        "kml:name",
        default="Circulation",
        namespaces=ns
    )

    for line in placemark.findall(
        ".//kml:LineString", ns
    ):

        coords = line.find(
            "kml:coordinates", ns
        )

        if coords is None or not coords.text:
            continue

        lats = []
        lons = []

        for point in coords.text.split():

            values = point.split(",")

            if len(values) < 2:
                continue

            try:
                lon = float(values[0])
                lat = float(values[1])
            except ValueError:
                continue

            lon = (lon + 180) % 360 - 180

            if not -90 <= lat <= 90:
                continue

            if lons and lons[-1] is not None:
                if abs(lon - lons[-1]) > 180:
                    lons.append(None)
                    lats.append(None)

            lons.append(lon)
            lats.append(lat)

        if len(lats) < 2:
            continue

        fig.add_trace(
            go.Scattergeo(
                lon=lons,
                lat=lats,
                mode="lines",
                name=name,
                line=dict(
                    width=2,
                    color=colors[
                        count % len(colors)
                    ]
                ),
                showlegend=False
            )
        )

        count += 1

fig.update_geos(

    projection_type=projection,

    projection_rotation=dict(
        lat=latitude,
        lon=longitude
    ),

    showland=True,
    landcolor="#263b32",

    showocean=True,
    oceancolor="#071e3d",

    showcountries=True,
    countrycolor="#607080",

    showcoastlines=True,
    coastlinecolor="#809090",

    showlakes=True,

    lataxis_showgrid=True,
    lonaxis_showgrid=True
)

fig.update_layout(
    height=750,
    paper_bgcolor="#081421",
    font_color="white",
    margin=dict(l=0, r=0, t=10, b=0)
)

st.metric("Circulation line features", count)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.download_button(
    "Download Google Earth KML",
    data=kml.read_bytes(),
    file_name=kml.name,
    mime="application/vnd.google-earth.kml+xml"
)

st.warning(
    "Idealized scientific model. "
    "Altitude is not represented in this "
    "2D geographic projection."
)

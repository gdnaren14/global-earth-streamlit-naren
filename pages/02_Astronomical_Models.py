from datetime import datetime, date, time, timezone
import calendar
import io
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from astropy.time import Time
from astropy.coordinates import (
    get_sun,
    EarthLocation,
    AltAz,
    ITRS
)
from astropy.utils import iers
import astropy.units as u

st.set_page_config(
    page_title="Astronomical Models",
    page_icon="☀️",
    layout="wide"
)

# Use bundled IERS data.
# Do not download large files automatically.

iers.conf.auto_download = False
iers.conf.iers_degraded_accuracy = "error"

st.title("☀️ Astronomical Digital Twin")

st.caption(
    "Astronomical time, Earth-Sun geometry "
    "and annual solar simulation"
)

# ----------------------------------------
# User controls
# ----------------------------------------

selected_date = st.sidebar.date_input(
    "Observation date",
    value=date.today(),
    min_value=date(1980, 1, 1),
    max_value=date(2050, 12, 31)
)

selected_time = st.sidebar.time_input(
    "Observation time (UTC)",
    value=time(12, 0)
)

latitude = st.sidebar.number_input(
    "Observer latitude",
    min_value=-90.0,
    max_value=90.0,
    value=12.9716,
    format="%.4f"
)

longitude = st.sidebar.number_input(
    "Observer longitude",
    min_value=-180.0,
    max_value=180.0,
    value=77.5946,
    format="%.4f"
)

year = st.sidebar.number_input(
    "Annual simulation year",
    min_value=1980,
    max_value=2050,
    value=selected_date.year,
    step=1
)

dt = datetime.combine(
    selected_date,
    selected_time
).replace(tzinfo=timezone.utc)

t = Time(dt, scale="utc")

# ----------------------------------------
# Astronomical time systems
# ----------------------------------------

st.header("1. Astronomical time systems")

rows = [
    ("UTC", t.utc.isot),
    ("Julian Date", str(t.utc.jd)),
    ("Modified Julian Date", str(t.utc.mjd)),
    ("TAI", t.tai.isot),
    ("Terrestrial Time", t.tt.isot),
    ("Barycentric Time", t.tdb.isot),
    (
        "Leap year",
        str(calendar.isleap(selected_date.year))
    )
]

try:

    rows.append(("UT1", t.ut1.isot))

    delta_t = (
        (t.tt.jd1 - t.ut1.jd1)
        + (t.tt.jd2 - t.ut1.jd2)
    ) * 86400

    rows.append(
        ("Delta-T", f"{delta_t:.6f} seconds")
    )

except Exception as error:

    st.warning(
        f"UT1 data unavailable: {error}"
    )

st.dataframe(
    pd.DataFrame(
        rows,
        columns=["Model", "Value"]
    ),
    use_container_width=True,
    hide_index=True
)

# ----------------------------------------
# Solar position
# ----------------------------------------

st.header("2. Solar position")

sun = get_sun(t)

c1, c2, c3 = st.columns(3)

c1.metric(
    "Solar declination",
    f"{sun.dec.deg:.4f}°"
)

c2.metric(
    "Solar right ascension",
    f"{sun.ra.deg:.4f}°"
)

c3.metric(
    "Earth-Sun distance",
    f"{sun.distance.to_value(u.au):.6f} AU"
)

try:

    location = EarthLocation.from_geodetic(
        lon=longitude * u.deg,
        lat=latitude * u.deg
    )

    horizontal = sun.transform_to(
        AltAz(
            obstime=t,
            location=location,
            pressure=0 * u.hPa
        )
    )

    c1, c2 = st.columns(2)

    c1.metric(
        "Solar elevation",
        f"{horizontal.alt.deg:.3f}°"
    )

    c2.metric(
        "Solar azimuth",
        f"{horizontal.az.deg:.3f}°"
    )

except Exception as error:

    st.warning(
        f"Local solar position unavailable: {error}"
    )

# ----------------------------------------
# Approximate daylight duration
# ----------------------------------------

def daylight_hours(lat, declination):

    phi = np.radians(lat)
    dec = np.radians(declination)

    x = -np.tan(phi) * np.tan(dec)

    angle = np.arccos(
        np.clip(x, -1, 1)
    )

    return 24 * angle / np.pi


st.metric(
    "Approximate daylight duration",
    f"{daylight_hours(latitude, sun.dec.deg):.2f} hours"
)

# ----------------------------------------
# Subsolar point
# ----------------------------------------

st.header("3. Earth-Sun geographic visualization")

subsolar = None

try:

    earth_sun = sun.transform_to(
        ITRS(obstime=t)
    )

    sub_lat = float(
        earth_sun.spherical.lat.deg
    )

    sub_lon = float(
        earth_sun.spherical.lon.wrap_at(
            180 * u.deg
        ).deg
    )

    subsolar = (sub_lat, sub_lon)

except Exception as error:

    st.warning(
        f"Earth orientation unavailable: {error}"
    )

fig = go.Figure()

fig.add_trace(
    go.Scattergeo(
        lat=[latitude],
        lon=[longitude],
        mode="markers+text",
        text=["Observer"],
        textposition="bottom center",
        marker=dict(
            size=10,
            color="cyan"
        ),
        name="Observer"
    )
)

if subsolar is not None:

    fig.add_trace(
        go.Scattergeo(
            lat=[sub_lat],
            lon=[sub_lon],
            mode="markers+text",
            text=["Subsolar point"],
            textposition="top center",
            marker=dict(
                size=16,
                color="yellow"
            ),
            name="Subsolar point"
        )
    )

    st.write(
        f"Subsolar latitude: {sub_lat:.4f}°"
    )

    st.write(
        f"Subsolar longitude: {sub_lon:.4f}°"
    )

fig.update_geos(
    projection_type="orthographic",
    projection_rotation=dict(
        lat=latitude,
        lon=longitude
    ),
    showland=True,
    landcolor="#385C43",
    showocean=True,
    oceancolor="#123456",
    showcountries=True,
    lataxis_showgrid=True,
    lonaxis_showgrid=True
)

fig.update_layout(
    height=600,
    margin=dict(l=0, r=0, t=10, b=0)
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# ----------------------------------------
# Annual astronomical simulation
# ----------------------------------------

st.header("4. Annual solar simulation")

@st.cache_data
def annual_simulation(year, latitude):

    dates = pd.date_range(
        start=f"{year}-01-01",
        end=f"{year}-12-31",
        freq="D"
    )

    times = Time(
        [
            d.strftime("%Y-%m-%d") + "T12:00:00"
            for d in dates
        ],
        scale="utc"
    )

    suns = get_sun(times)

    declination = suns.dec.deg

    distance = suns.distance.to_value(u.au)

    daylight = daylight_hours(
        latitude,
        declination
    )

    irradiance = 1361 / distance**2

    return pd.DataFrame({
        "Date": dates,
        "Julian_Date": times.utc.jd,
        "Solar_Declination_deg": declination,
        "Solar_RA_deg": suns.ra.deg,
        "Earth_Sun_Distance_AU": distance,
        "Daylight_hours": daylight,
        "TOA_Normal_Irradiance_W_m2": irradiance
    })


if st.button("Generate annual simulation"):

    st.session_state["annual_data"] = (
        annual_simulation(
            int(year),
            latitude
        )
    )

    st.session_state["annual_year"] = int(year)
    st.session_state["annual_latitude"] = latitude

if "annual_data" in st.session_state:

    df = st.session_state["annual_data"]

    simulation_year = st.session_state[
        "annual_year"
    ]

    simulation_latitude = st.session_state[
        "annual_latitude"
    ]

    st.caption(
        f"Generated year: {simulation_year}, "
        f"latitude: {simulation_latitude}°"
    )

    st.metric("Simulation days", len(df))

    for column in [
        "Solar_Declination_deg",
        "Daylight_hours",
        "Earth_Sun_Distance_AU",
        "TOA_Normal_Irradiance_W_m2"
    ]:

        st.subheader(
            column.replace("_", " ")
        )

        st.line_chart(
            df.set_index("Date")[column]
        )

    st.dataframe(
        df,
        use_container_width=True
    )

    st.download_button(
        "Download annual astronomical CSV",
        data=df.to_csv(index=False),
        file_name=(
            f"astronomy_{simulation_year}.csv"
        ),
        mime="text/csv"
    )

# ----------------------------------------
# Google Earth Pro export
# ----------------------------------------

st.header("5. Google Earth Pro export")

KML_NS = "http://www.opengis.net/kml/2.2"

ET.register_namespace("", KML_NS)


def tag(name):
    return f"{{{KML_NS}}}{name}"


def generate_kml():

    root = ET.Element(tag("kml"))

    document = ET.SubElement(
        root, tag("Document")
    )

    ET.SubElement(
        document, tag("name")
    ).text = "Astronomical Digital Twin"

    points = [
        ("Observer", latitude, longitude)
    ]

    if subsolar is not None:

        points.append(
            (
                "Subsolar Point",
                subsolar[0],
                subsolar[1]
            )
        )

    for name, lat, lon in points:

        placemark = ET.SubElement(
            document, tag("Placemark")
        )

        ET.SubElement(
            placemark, tag("name")
        ).text = name

        stamp = ET.SubElement(
            placemark, tag("TimeStamp")
        )

        ET.SubElement(
            stamp, tag("when")
        ).text = dt.isoformat().replace(
            "+00:00", "Z"
        )

        point = ET.SubElement(
            placemark, tag("Point")
        )

        ET.SubElement(
            point, tag("coordinates")
        ).text = f"{lon},{lat},0"

    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True
    )


kml_data = generate_kml()

buffer = io.BytesIO()

with zipfile.ZipFile(
    buffer,
    "w",
    zipfile.ZIP_DEFLATED
) as archive:

    archive.writestr(
        "doc.kml",
        kml_data
    )

c1, c2 = st.columns(2)

c1.download_button(
    "Download Astronomy KML",
    data=kml_data,
    file_name="astronomy.kml",
    mime="application/vnd.google-earth.kml+xml"
)

c2.download_button(
    "Download Astronomy KMZ",
    data=buffer.getvalue(),
    file_name="astronomy.kmz",
    mime="application/vnd.google-earth.kmz"
)

st.info(
    "Open the downloaded KML or KMZ "
    "using Google Earth Pro."
)

st.caption(
    "Scientific limitations: Astropy built-in "
    "solar model, bundled IERS data, geometric "
    "daylight approximation without refraction. "
    "Irradiance is top-of-atmosphere normal "
    "irradiance, not surface solar radiation."
)

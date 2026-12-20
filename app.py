
from pathlib import Path
import streamlit as st

st.set_page_config(
    page_title="Global Earth Digital Twin",
    page_icon="🌍",
    layout="wide"
)

BASE = Path(__file__).resolve().parent

# ----------------------------------------
# Home page
# ----------------------------------------

def home():

    st.title("🌍 Global Earth Digital Twin")

    st.write(
        "Scientific simulation and visualization"
    )

    st.success("Streamlit application is running.")

    st.subheader("Application diagnostics")

    for filename, title in PAGE_FILES:

        path = BASE / filename

        if path.exists() and path.stat().st_size > 0:

            st.success(
                f"{title}: File available"
            )

        else:

            st.error(
                f"{title}: Missing or empty file"
            )

    st.subheader("Scientific libraries")

    for filename in [
        "earth_models.py",
        "lunar_models.py"
    ]:

        path = BASE / filename

        if path.exists():

            st.write(
                filename,
                path.stat().st_size,
                "bytes"
            )

        else:

            st.error(f"Missing: {filename}")

    st.subheader("Google Earth Pro")

    st.write(
        "Use the Google Earth Pro page "
        "to download KML and KMZ files."
    )


# ----------------------------------------
# Register scientific pages
# ----------------------------------------

PAGE_FILES = [

    (
        "pages/01_Atmospheric_Circulation.py",
        "Atmospheric Circulation"
    ),

    (
        "pages/02_Astronomical_Models.py",
        "Astronomical Models"
    ),

    (
        "pages/03_Earth_Rotation.py",
        "Earth Rotation"
    ),

    (
        "pages/04_Earth_Orbit.py",
        "Earth Orbit"
    ),

    (
        "pages/05_Solar_Radiation.py",
        "Solar Radiation"
    ),

    (
        "pages/06_Lunar_Orbit.py",
        "Lunar Orbit"
    ),

    (
        "pages/19_Google_Earth_Pro.py",
        "Google Earth Pro"
    ),

    (
        "pages/21_Atmospheric_Circulation_Plotly.py",
        "Atmospheric Circulation Plotly"
    )
]

home_page = st.Page(
    home,
    title="Home",
    icon="🏠",
    default=True
)

scientific_pages = []

for filename, title in PAGE_FILES:

    path = BASE / filename

    if path.exists() and path.stat().st_size > 0:

        scientific_pages.append(
            st.Page(
                filename,
                title=title
            )
        )

navigation = st.navigation({
    "Main": [home_page],

    "Scientific Applications": scientific_pages,

    "Space Radiation": [
        st.Page(
            "pages/136_Live_Space_Radiation.py",
            title="Live Space Radiation"
        ),
        st.Page(
            "pages/138_Solar_Proton_Flux.py",
            title="Solar Proton Flux"
        ),
        st.Page(
            "pages/139_Solar_Electron_Flux.py",
            title="Solar Electron Flux"
        ),
        st.Page(
            "pages/144_Space_Radiation_Data_Status.py",
            title="Space Radiation Data Status"
        ),
    ],
})

navigation.run()

navigation.run()

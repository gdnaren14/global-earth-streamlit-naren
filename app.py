"""Global Earth Digital Twin — grouped, automatic Streamlit navigation."""

from collections import Counter
from pathlib import Path
import re
import streamlit as st

st.set_page_config(
    page_title="Global Earth Digital Twin",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE = Path(__file__).resolve().parent
PAGES = BASE / "pages"

SEISMIC_GROUP = "Earthquake & Seismic Monitoring"
COASTAL_GROUP = "Coastline & Coastal Monitoring"
COASTAL_IDS = set(range(370, 388))

# ---------------------------------------------
# Scientific application groups
# ---------------------------------------------

GROUP_ORDER = [
    COASTAL_GROUP,
    SEISMIC_GROUP,
    "Scientific Applications",
    "Live Weather & Atmosphere",
    "Rainfall, Monsoon & Hydrology",
    "Cyclones, Storms & Landfall",
    "Ocean & Marine",
    "Air Quality & Atmospheric Composition",
    "Forecasts & Historical Timelines",
    "Satellite & Earth Observation",
    "Geophysics & Natural Hazards",
    "Google Earth Pro",
    "Space Radiation",
    "NASA RadLab",
    "NASA OMNI Space Weather",
    "Other Scientific Applications",
]

EXPECTED = (
    "01_Atmospheric_Circulation.py",
    "02_Astronomical_Models.py",
    "03_Earth_Rotation.py",
    "04_Earth_Orbit.py",
    "05_Solar_Radiation.py",
    "06_Lunar_Orbit.py",
    "19_Google_Earth_Pro.py",
    "21_Atmospheric_Circulation_Plotly.py",
    "22_Live_Global_Earth.py",
    "23_Live_Wind.py",
    "24_Live_Waves.py",
    "25_Live_Temperature.py",
    "29_Live_Ocean.py",
    "30_Live_Rainfall.py",
    "31_Live_Clouds.py",
    "32_Live_Pressure.py",
    "61_Global_Precipitation.py",
    "62_Accumulated_Rainfall.py",
    "74_Satellite_Global_Earth.py",
    "84_Satellite_Cyclone.py",
    "89_Satellite_Orbit.py",
    "90_Satellite_Data_Status.py",
    "107_Global_Wind_Circulation.py",
    "109_Global_Monsoon_Monitor.py",
    "113_Global_Rainfall_Monitor.py",
    "126_Global_Storm_Cyclone_Monitor.py",
    "129_Global_Satellite_Clouds_and_Water_Vapour.py",
    "136_Live_Space_Radiation.py",
    "138_Solar_Proton_Flux.py",
    "139_Solar_Electron_Flux.py",
    "144_Space_Radiation_Data_Status.py",
    "145_NASA_RadLab.py",
    "146_RadLab_ISS_Telemetry.py",
    "147_RadLab_Deep_Space.py",
    "148_RadLab_Data_Status.py",
    "149_NASA_OMNI.py",
    "150_OMNI_Solar_Wind.py",
    "151_OMNI_Magnetic_Field.py",
    "152_OMNI_Plasma.py",
    "153_OMNI_Geomagnetic_Indices.py",
    "154_OMNI_Data_Status.py",
)

# V1.0I (250–261) was not released in the cumulative V1.0L package.

EXPECTED_SEISMIC_IDS = (
    set(range(157, 250)) |
    set(range(262, 292)) |
    set(range(310, 370))
)

QUICK_IDS = (
    157, 158, 159, 160, 161,
    201, 262, 271, 272, 274,
    279, 280, 281,
    282, 283, 284, 285, 286,
    287, 288, 289, 290, 291,
    *range(310, 370)
)

SEISMIC_ASSETS = (
    "live_engine/tectonic_v10c/ui.py",
    "data/tectonic_v10c/templates/gnss.csv",
    "google_earth/tectonic_v10c/deformation_reference.kmz",
    "live_engine/tectonic_v10b/ui.py",
    "data/tectonic_v10b/templates/authorized_events.csv",
    "google_earth/tectonic_v10b/live_timeline_network.kml",
    "data/tectonic_v10a/regions.json",
    "data/tectonic_v10a/districts.json",
    "live_engine/tectonic_v10a/ui.py",
    "google_earth/tectonic_v10a/india_tectonic_atlas.kmz",
    "data/seismic/assets/PB2002_boundaries.geojson",
    "data/seismic/assets/PB2002_ATTRIBUTION.md",
    "data/seismic/assets/PB2002_LICENSE.md",
    "data/seismic/assets/intraplate_cross_section.png",
    "data/seismic/assets/south_asia_plate_boundaries.png",
    "data/seismic/assets/tectonic_context.png",
    "live_engine/seismic_v10a/ui.py",
    "live_engine/seismic_v10j/ui.py",
    "live_engine/seismic_v10k/ui.py",
    "data/seismic_v10j/fixtures/reports.json",
    "data/seismic_v10k/latest/usgs_snapshot.json",
    "live_engine/seismic_v10l/__init__.py",
    "live_engine/seismic_v10l/terrain.py",
    "live_engine/seismic_v10l/research.py",
    "live_engine/seismic_v10l/graphics.py",
    "live_engine/seismic_v10l/kml.py",
    "live_engine/seismic_v10l/ui.py",
    "data/seismic_v10l/fixtures/etopo_2022_region.csv",
    "data/seismic_v10l/fixtures/terrain_provenance.json",
    "data/seismic_v10l/fixtures/synthetic_gnss_enu.csv",
    "google_earth/seismic_v10l/terrain_overlay.kmz",
    "google_earth/seismic_v10l/regional_historical_depths.kml",
    "live_engine/seismic_mining/__init__.py",
    "live_engine/seismic_mining/records.py",
    "live_engine/seismic_mining/signals.py",
    "live_engine/seismic_mining/review.py",
    "live_engine/seismic_mining/graphics.py",
    "live_engine/seismic_mining/exports.py",
    "live_engine/seismic_mining/ui.py",
    "data/seismic_mining/fixtures/mining_activity_template.csv",
    "google_earth/seismic_mining/mining_evidence_review.kmz",
    "live_engine/seismic_mining_v10b/evidence.py",
    "live_engine/seismic_mining_v10b/response.py",
    "live_engine/seismic_mining_v10b/ui.py",
    "live_engine/seismic_mining_v10b/exports.py",
    "data/seismic_mining_v10b/fixtures/manifest_template.json",
    "data/seismic_mining_v10b/fixtures/source_report_template.json",
    "data/seismic_mining_v10b/fixtures/data_request_checklist.txt",
    "google_earth/seismic_mining_v10b/regional_evidence_overview.kmz",
)


# ---------------------------------------------
# Page identification
# ---------------------------------------------

def page_number(path):

    match = re.match(
        r"^(\d+)[_ .-]",
        path.stem
    )

    return int(match.group(1)) if match else 99999


def page_name(path):

    return re.sub(
        r"^\d+[_ .-]+",
        "",
        path.stem
    )


# ---------------------------------------------
# Category selection
# ---------------------------------------------

def category(path):

    n = page_number(path)

    s = page_name(path).lower().replace("-", "_")

    # Dedicated coastal pages are registered before generic keyword categories.
    if n in COASTAL_IDS:
        return COASTAL_GROUP

    # Earthquake monitoring takes precedence.

    if 157 <= n <= 291 or 310 <= n <= 369 or any(
        x in s for x in (
            "earthquake",
            "seismic",
            "seismometer",
            "seismogram",
            "tectonic",
            "western_ghats",
            "dharwar_craton",
            "crustal_depth",
            "geological_digital_twin",
            "gnss_displacement",
            "mining_",
            "quarry_activity",
        )
    ):
        return SEISMIC_GROUP

    if "omni" in s:
        return "NASA OMNI Space Weather"

    if "radlab" in s:
        return "NASA RadLab"

    if 136 <= n <= 144 or any(
        x in s for x in (
            "space_radiation",
            "solar_proton",
            "solar_electron",
            "radiation_belt",
            "cosmic_ray",
            "south_atlantic_anomaly",
        )
    ):
        return "Space Radiation"

    if "google_earth" in s:
        return "Google Earth Pro"

    if "landfall" in s:
        return "Cyclones, Storms & Landfall"

    if 74 <= n <= 90 or any(
        x in s for x in (
            "satellite",
            "sentinel",
            "modis",
            "viirs",
            "landsat",
        )
    ):
        return "Satellite & Earth Observation"

    if 60 <= n <= 73 or any(
        x in s for x in (
            "rainfall",
            "precipitation",
            "monsoon",
            "hydrolog",
            "flood",
            "river",
            "drought",
            "runoff",
            "soil_moisture",
            "groundwater",
            "evapotranspiration",
        )
    ):
        return "Rainfall, Monsoon & Hydrology"

    if any(
        x in s for x in (
            "cyclone",
            "storm",
            "hurricane",
            "typhoon"
        )
    ):
        return "Cyclones, Storms & Landfall"

    if 53 <= n <= 59 or any(
        x in s for x in (
            "timeline",
            "playback"
        )
    ):
        return "Forecasts & Historical Timelines"

    if 26 <= n <= 28 or 34 <= n <= 40 or any(
        x in s for x in (
            "air_quality",
            "pm25",
            "pm10",
            "aerosol",
            "atmospheric_composition",
        )
    ):
        return "Air Quality & Atmospheric Composition"

    if 41 <= n <= 52 or n in (24, 29) or any(
        x in s for x in (
            "ocean",
            "marine",
            "wave",
            "swell",
            "salinity",
            "sea_surface",
        )
    ):
        return "Ocean & Marine"

    if 91 <= n <= 106 or any(
        x in s for x in (
            "volcano",
            "tsunami",
            "geomagnetic",
            "magnetic_field",
            "geophys",
            "ionospheric",
        )
    ):
        return "Geophysics & Natural Hazards"

    if n <= 21 or any(
        x in s for x in (
            "astronom",
            "earth_rotation",
            "earth_orbit",
            "lunar_orbit",
        )
    ):
        return "Scientific Applications"

    if 22 <= n <= 33 or any(
        x in s for x in (
            "wind",
            "weather",
            "atmospher",
            "temperature",
            "cloud",
            "pressure",
        )
    ):
        return "Live Weather & Atmosphere"

    return "Other Scientific Applications"


# ---------------------------------------------
# Discover valid Python pages
# ---------------------------------------------

def discover_pages():

    available = []
    skipped = []

    for path in sorted(
        PAGES.glob("*.py"),
        key=lambda p: (
            page_number(p),
            p.name.casefold(),
            p.name
        ),
    ):

        if (
            path.name.startswith(("_", ".", "test_"))
            or not path.is_file()
        ):
            continue

        try:

            source = path.read_bytes()

            if not source.strip():
                raise ValueError("Empty file")

            compile(source, str(path), "exec")

            available.append(path)

        except (OSError, ValueError, SyntaxError) as exc:

            skipped.append(
                (path.name, str(exc))
            )

    return available, skipped


# ---------------------------------------------
# Build navigation catalogue
# ---------------------------------------------

def build_catalog(paths):

    labels = [
        page_name(p).replace("_", " ").strip()
        or p.stem
        for p in paths
    ]

    label_counts = Counter(
        label.casefold()
        for label in labels
    )

    used_routes = {"home", "seismic_setup_status"}

    entries = []

    for path, label in zip(paths, labels):

        route = re.sub(
            r"[^A-Za-z0-9_-]+",
            "_",
            page_name(path)
        ).strip("_-") or "page"

        candidate = route
        suffix = 2

        while candidate.casefold() in used_routes:

            candidate = f"{route}_{suffix}"

            suffix += 1

        used_routes.add(candidate.casefold())

        if label_counts[label.casefold()] > 1:

            label = f"{label} ({path.stem})"

        entries.append({

            "file": path.name,

            "number": page_number(path),

            "title": label,

            "group": category(path),

            "page": st.Page(
                path.relative_to(BASE).as_posix(),
                title=label,
                url_path=candidate,
            ),

        })

    return entries


# ---------------------------------------------
# Home page
# ---------------------------------------------

def home():

    st.title("🌍 Global Earth Digital Twin")

    st.write(
        "Scientific simulation and visualization · COASTAL-V1.0A + TECTONIC-V1.0C"
    )

    st.success(
        "Streamlit application is running."
    )

    seismic = [
        e for e in CATALOG
        if e["group"] == SEISMIC_GROUP
    ]

    c1, c2 = st.columns(2)

    c1.metric(
        "Registered scientific pages",
        len(CATALOG)
    )

    c2.metric(
        "Registered seismic pages",
        len(seismic)
    )

    # -----------------------------------------
    # Earthquake quick access
    # -----------------------------------------

    coast = [e for e in CATALOG if e["group"] == COASTAL_GROUP]
    st.subheader(COASTAL_GROUP)
    st.caption(f"{len(coast)} installed coastal tools • shared Natural Earth coastline")
    for number in (384, 370, 372, 379, 381, 386, 387):
        for entry in coast:
            if entry["number"] == number:
                st.page_link(entry["page"], label=entry["title"])
    with st.expander("Coastal package status"):
        absent = sorted(COASTAL_IDS - {e["number"] for e in coast})
        if absent:
            st.warning(f"Missing coastal page IDs: {absent}")
        else:
            st.success("All 18 coastal page scripts found.")
        for asset in ("data/coastal_v10a/coastlines.geojson",
                      "live_engine/coastal_v10a/ui.py",
                      "google_earth/coastal_v10a/coastline_atlas.kmz"):
            st.write(asset, "Available" if (BASE / asset).is_file() else "Missing")
        st.caption("Presence check only; live data and dependencies are not tested by navigation.")

    st.subheader(
        "Earthquake & Seismic Monitoring"
    )

    for entry in seismic:
        if entry["number"] == 369:
            st.page_link(entry["page"], label="Open TECTONIC-V1.0C Regional Deformation Monitor")
        elif entry["number"] == 359:
            st.page_link(entry["page"], label="Open TECTONIC-V1.0B Regional GIS Monitor")
        elif entry["number"] == 349:
            st.page_link(entry["page"], label="Open TECTONIC-V1.0A integrated live explorer")
        elif entry["number"] == 342:
            st.page_link(entry["page"], label="Open all Karnataka districts")

    if not seismic:

        st.warning(
            "No seismic scripts found. "
            "Upload the seismic pages and "
            "their matching live_engine "
            "and data folders."
        )

    else:

        st.caption(
            "Quick links to available "
            "regional earthquake applications, including the new tectonic atlas and live event explorer."
        )

        for number in QUICK_IDS:

            for entry in seismic:

                if entry["number"] == number:

                    st.page_link(
                        entry["page"],
                        label=entry["title"]
                    )

    st.caption(
        "A blank provider catalogue is not "
        "proof that no earthquakes occurred."
    )

    st.page_link(SETUP_PAGE, label="Seismic setup & data status")

    # -----------------------------------------
    # Search scientific applications
    # -----------------------------------------

    search = st.text_input(

        "Find an application",

        placeholder=(
            "Earthquake, Hassan, rainfall, "
            "satellite, wind, OMNI..."
        ),

    ).strip().casefold()

    st.subheader("Scientific applications")

    shown = 0

    for group in GROUP_ORDER:

        matches = [

            e for e in CATALOG

            if e["group"] == group

            and (
                not search

                or search in (
                    f"{e['title']} "
                    f"{e['file']} {group}"
                ).casefold()
            )

        ]

        if matches:

            shown += len(matches)

            with st.expander(

                f"{group} ({len(matches)})",

                expanded=bool(search)

            ):

                for entry in matches:

                    st.page_link(
                        entry["page"],
                        label=entry["title"]
                    )

    if shown == 0:

        st.info(
            "No registered page matches your search."
        )

    if not any(
        "landfall" in e["file"].casefold()
        for e in CATALOG
    ):

        st.info(
            "No dedicated Landfall page was "
            "discovered. Upload it if required."
        )

    # -----------------------------------------
    # Seismic installation diagnostics
    # -----------------------------------------

    with st.expander(
        "Seismic installation diagnostics"
    ):

        ids = {
            e["number"]
            for e in seismic
        }

        missing_ids = sorted(
            EXPECTED_SEISMIC_IDS - ids
        )

        st.write(
            "V1.0L + Mining V1.0B + TECTONIC-V1.0C expected seismic page numbers:",
            len(EXPECTED_SEISMIC_IDS)
        )

        st.write(
            "Missing expected seismic page numbers:",
            len(missing_ids)
        )

        if missing_ids:

            st.code(
                ", ".join(map(str, missing_ids)),
                language="text"
            )

        st.dataframe([

            {

                "File": name,

                "Status": "Available"

                if (
                    (BASE / name).is_file()
                    and
                    (BASE / name).stat().st_size > 0
                )

                else "Missing or empty",

            }

            for name in SEISMIC_ASSETS

        ], hide_index=True)

        st.caption(
            "Files are checked for presence only; "
            "this does not verify live observations."
        )

    # -----------------------------------------
    # Application diagnostics
    # -----------------------------------------

    with st.expander(
        "Application diagnostics"
    ):

        present = {
            e["file"]
            for e in CATALOG
        }

        missing = [
            name for name in EXPECTED
            if name not in present
        ]

        st.write(
            f"Valid pages: {len(CATALOG)}"
        )

        st.write(
            "Known optional/expected pages "
            f"not registered: {len(missing)}"
        )

        if missing:

            st.code(
                "\n".join(missing),
                language="text"
            )

        for name, reason in SKIPPED:

            st.warning(
                f"{name}: {reason}"
            )

        st.caption(
            "File and syntax checks do not "
            "verify dependencies, data providers, "
            "or individual page runtime behavior."
        )

    # -----------------------------------------
    # Scientific libraries
    # -----------------------------------------

    with st.expander(
        "Scientific libraries"
    ):

        for filename in (
            "earth_models.py",
            "lunar_models.py"
        ):

            path = BASE / filename

            if path.is_file():

                st.write(
                    f"{filename}: "
                    f"{path.stat().st_size} bytes"
                )

            else:

                st.warning(
                    f"Missing optional library: {filename}"
                )

    # -----------------------------------------
    # Google Earth Pro
    # -----------------------------------------

    st.subheader("Google Earth Pro")

    st.write(
        "Open the Google Earth Pro page "
        "to download available KML/KMZ files."
    )


# ---------------------------------------------
# Discover and register scientific pages
# ---------------------------------------------

def seismic_setup_status():
    st.title("Earthquake & Seismic Monitoring — setup & data status")
    present = {e["number"] for e in CATALOG if e["group"] == SEISMIC_GROUP}
    missing = sorted(EXPECTED_SEISMIC_IDS - present)
    st.metric("Registered seismic applications", len(present))
    st.metric("Expected seismic applications (released packages)", len(EXPECTED_SEISMIC_IDS))
    if missing:
        st.warning("Missing seismic page IDs: " + ", ".join(map(str, missing)))
        st.info("Extract the release ZIP and upload individual Python files directly into the repository root pages/ directory. Do not upload only the ZIP or a nested release folder.")
    else:
        st.success("All expected seismic page IDs are registered.")
    if not PAGES.is_dir():
        st.error("The root pages/ directory is missing.")
    for name, reason in SKIPPED:
        st.warning(f"Skipped {name}: {reason}")
    st.dataframe([{"File": name, "Status": "Available" if (BASE / name).is_file() and (BASE / name).stat().st_size else "Missing or empty"} for name in SEISMIC_ASSETS], hide_index=True)
    st.caption("Presence and syntax only; not a scientific or provider validation. Ensure Streamlit deploys main and the root app.py; reboot after committing.")
    st.markdown("[GitHub repository](https://github.com/gdnaren14/global-earth-streamlit-naren) · [Streamlit Community Cloud](https://share.streamlit.io/)")

VALID, SKIPPED = discover_pages()

CATALOG = build_catalog(VALID)
SETUP_PAGE = st.Page(seismic_setup_status, title="Seismic setup & data status", url_path="seismic_setup_status")

navigation_groups = {

    "Main": [

        st.Page(
            home,
            title="Home",
            icon="🏠",
            default=True
        )

    ]

}

for group in GROUP_ORDER:

    registered = [

        e["page"]

        for e in CATALOG

        if e["group"] == group

    ]

    if group == SEISMIC_GROUP:
        navigation_groups[group] = [SETUP_PAGE, *registered]
    elif registered:
        navigation_groups[group] = registered


# ---------------------------------------------
# Run Streamlit navigation
# ---------------------------------------------

navigation = st.navigation(
    navigation_groups,
    position="sidebar"
)

navigation.run()

from pathlib import Path
import streamlit as st

st.set_page_config(
    page_title="Global Earth Digital Twin",
    page_icon="🌍",
    layout="wide"
)

BASE = Path(__file__).resolve().parent
PAGES_DIR = BASE / "pages"

# ------------------------------------
# Discover available application pages
# ------------------------------------

page_files = sorted(
    PAGES_DIR.glob("*.py")
)

page_files = [
    p for p in page_files
    if p.stat().st_size > 0
    and not p.name.startswith("_")
    and not p.name.startswith("test_")
]

def page_title(path):

    name = path.stem

    parts = name.split("_", 1)

    if len(parts) == 2 and parts[0].isdigit():
        name = parts[1]

    return name.replace("_", " ")


# ------------------------------------
# Homepage
# ------------------------------------

def home():

    st.title("🌍 Global Earth Digital Twin")

    st.success("Application is running.")

    st.write(
        "Astronomy, atmospheric circulation, "
        "ocean circulation and natural disasters."
    )

    st.metric(
        "Available applications",
        len(page_files)
    )

    st.subheader("Scientific Applications")

    for path in page_files:

        st.write(
            "✅",
            page_title(path)
        )

    st.subheader("Scientific Libraries")

    libraries = [
        "earth_models.py",
        "lunar_models.py",
        "ocean_models.py"
    ]

    for filename in libraries:

        path = BASE / filename

        if path.exists() and path.stat().st_size > 0:

            st.success(
                f"{filename}: "
                f"{path.stat().st_size} bytes"
            )

        else:

            st.warning(
                f"{filename}: Missing or empty"
            )

    st.subheader("Google Earth Pro")

    st.write(
        "Download KML and KMZ files "
        "from the scientific applications."
    )


# ------------------------------------
# Register navigation
# ------------------------------------

home_page = st.Page(
    home,
    title="Home",
    default=True
)

scientific_pages = []

for path in page_files:

    scientific_pages.append(

        st.Page(
            str(path.relative_to(BASE)),
            title=page_title(path),
            url_path=path.stem.lower()
        )

    )

navigation = st.navigation(
    [home_page] + scientific_pages
)

navigation.run()


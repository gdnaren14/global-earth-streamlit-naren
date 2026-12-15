from pathlib import Path
import base64

import streamlit as st
import streamlit.components.v1 as components



st.set_page_config(
    page_title="Global Earth Digital Twin",
    layout="wide"
)

BASE = Path(__file__).resolve().parent
DATA = BASE / "GEV_V1_2"

st.title("Global Earth Digital Twin")
st.caption("GEV V1.2 - Atmospheric Circulation")

st.sidebar.header("Visualization")

mode = st.sidebar.radio(
    "Select platform",
    [
        "CesiumJS 3D Globe",
        "Google Earth Pro",
        "Project Files"
    ]
)

def find_file(filename):
    matches = sorted(
        p for p in BASE.rglob("*")
        if p.is_file()
        and p.name.lower() == filename.lower()
    )

    return matches[0] if matches else BASE / filename


kml = find_file("circulation.kml")
kmz = find_file("circulation.kmz")
with st.sidebar.expander("File diagnostics"):

    st.write("Repository path:", str(BASE))

    st.write("KML path:", str(kml))
    st.write("KML found:", kml.exists())

    st.write("KMZ path:", str(kmz))
    st.write("KMZ found:", kmz.exists())

    st.write("Available KML files:")

    for path in BASE.rglob("*.kml"):
        st.write(str(path.relative_to(BASE)))

    st.write("Available KMZ files:")

    for path in BASE.rglob("*.kmz"):
        st.write(str(path.relative_to(BASE)))
        
if mode == "CesiumJS 3D Globe":

    st.subheader("Global Atmospheric Circulation")

    if kml.exists():

        encoded = base64.b64encode(
            kml.read_bytes()
        ).decode("ascii")

        html = """
        <html>
        <head>
        <script src="https://cdn.jsdelivr.net/npm/cesium@1.127.0/Build/Cesium/Cesium.js"></script>

        <link rel="stylesheet"
        href="https://cdn.jsdelivr.net/npm/cesium@1.127.0/Build/Cesium/Widgets/widgets.css">

        <style>
        html, body, #globe {
            width: 100%;
            height: 100%;
            margin: 0;
            overflow: hidden;
        }
        </style>
        </head>

        <body>
        <div id="globe"></div>

        <script>

        const viewer = new Cesium.Viewer("globe", {
            baseLayer: false,
            baseLayerPicker: false,
            geocoder: false,
            terrainProvider:
                new Cesium.EllipsoidTerrainProvider(),
            animation: true,
            timeline: true
        });

        viewer.scene.globe.baseColor =
            Cesium.Color.DARKSLATEBLUE;

        const bytes = Uint8Array.from(
            atob("__KML_DATA__"),
            c => c.charCodeAt(0)
        );

        const blob = new Blob(
            [bytes],
            {
                type:
                "application/vnd.google-earth.kml+xml"
            }
        );

        Cesium.KmlDataSource.load(blob, {
            camera: viewer.scene.camera,
            canvas: viewer.scene.canvas
        }).then(function(source) {

            viewer.dataSources.add(source);

            viewer.camera.setView({
                destination:
                    Cesium.Cartesian3.fromDegrees(
                        78, 13, 22000000
                    )
            });

        }).catch(function(error) {

            document.body.innerText =
                "KML loading error: " + error;

        });

        </script>
        </body>
        </html>
        """

        html = html.replace(
            "__KML_DATA__",
            encoded
        )

        components.html(html, height=750)

        st.warning(
            "Idealized circulation model. "
            "GEV V1.2 coordinate correction is pending."
        )

    else:
        st.error("circulation.kml not found")

elif mode == "Google Earth Pro":

    st.subheader("Google Earth Pro Downloads")

    for path in [kml, kmz]:

        if path.exists():

            st.download_button(
                label=f"Download {path.name}",
                data=path.read_bytes(),
                file_name=path.name
            )

        else:
            st.warning(f"{path.name} not found")

    st.info(
        "Download the KMZ file and open it "
        "using Google Earth Pro."
    )

else:

    st.subheader("Project Source Files")

    if DATA.exists():

        for path in sorted(DATA.rglob("*")):

            if path.is_file():

                st.write(str(path.relative_to(BASE)))

    else:
        st.error("GEV_V1_2 folder not found")

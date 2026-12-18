"""Read-only provider imagery page; browsing cannot spend the owner's API quota."""
import os
from pathlib import Path
import streamlit as st
from live_engine import copernicus_sentinel as C
st.title("Copernicus Sentinel-2 regional imagery")
st.caption("Recent provider browse composite, not a continuous live satellite video or a global observation.")
root=Path(__file__).resolve().parents[1]/"data/copernicus/sentinel2"
mode=st.radio("Data source",["Local published archive","Hosted published archive"])
try:
    if mode.startswith("Hosted"):
        url=os.environ.get("COPERNICUS_SENTINEL_MANIFEST_URL","")
        if not url:
            try:url=st.secrets.get("COPERNICUS_SENTINEL_MANIFEST_URL","")
            except (FileNotFoundError,KeyError):pass
        if not url:st.info("Configure a trusted HTTPS manifest URL in app secrets.");st.stop()
        raw,m=C.remote(url)
    else:raw,m=C.read(root)
except FileNotFoundError:
    st.info("No downloaded Sentinel image yet. Run the authorized acquisition command in the README.");st.stop()
except Exception:
    st.warning("Published archive is unavailable or invalid. Check the acquisition host and manifest.");st.stop()
st.caption(C.attribution(m))
st.write("Search interval:",m["from"],"to",m["to"])
st.caption("This is the requested mosaic interval, not the precise observation time. Cloud, swath and masking gaps may remain.")
st.write("Retrieved UTC:",m["retrieved_utc"],"| Valid pixels:",f'{100*m["valid_fraction"]:.1f}%')
st.image(raw,caption=m["layer"].replace("_"," "))
st.caption("Area (west, south, east, north): "+str(m["bbox"]))
if m["layer"]=="ndvi":st.caption("Illustrative NDVI color visualization; not a quantitative NDVI raster. Some cloud/shadow classes masked.")
st.download_button("Google Earth Pro KMZ",C.kmz(raw,m),"sentinel2.kmz","application/vnd.google-earth.kmz")
st.json(m)

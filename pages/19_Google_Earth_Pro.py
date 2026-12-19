from pathlib import Path
import streamlit as st
from kml_live import network_link
st.title("Google Earth Pro")
root=Path(__file__).resolve().parents[1]
st.write("Download a validated KML/KMZ and open in Google Earth Pro.")
for name in ["circulation.kml","circulation.kmz"]:
    path=root/name
    if path.exists():
        st.warning(f"{name}: review coordinate validation before use.")
        st.download_button(name,path.read_bytes(),name)
    else: st.info(f"{name} not present in repository root.")
url=st.text_input("Public HTTPS KML snapshot URL")
if url:
    try:
        st.download_button("Download NetworkLink",network_link(url),
                           "earth_networklink.kml")
    except ValueError as e:st.error(str(e))
st.caption("NetworkLink refreshes only while open. "
           "A publisher must independently update the hosted KML.")

"""Independent educational fallback (not measured global circulation)."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from kml_live import points_kml
st.title("Atmospheric circulation: schematic")
month=st.slider("Month",1,12,6)
itcz=8*np.sin(2*np.pi*(month-3)/12)
lat=np.arange(-80,81,10)
lon=np.arange(-180,180,15)
records=[]
for y in lat:
    for x in lon:
        zone="Trades" if abs(y)<30 else "Westerlies" if abs(y)<60 else "Polar easterlies"
        records.append({"lat":int(y),"lon":int(x),"name":zone})
df=pd.DataFrame(records)
fig=px.scatter_geo(df,lat="lat",lon="lon",color="name",
                   projection="orthographic")
st.plotly_chart(fig,use_container_width=True)
st.write(f"Illustrative ITCZ latitude: {itcz:.1f} degrees")
st.caption("Schematic zones and a seasonal proxy, not live wind.")
st.download_button("Download KML",points_kml(records,"Synthetic zones"),
                   "schematic_zones.kml")

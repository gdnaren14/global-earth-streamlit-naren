"""Upload a normalized wave, temperature, PM or other scalar grid."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from scalar_grid_tools import scalar_demo,load_scalar,validate_scalar,scalar_kmz
st.title("Global scalar field lab")
f=st.file_uploader("Upload regular global scalar JSON",type="json")
try:
    g=scalar_demo() if f is None else load_scalar(f.getvalue())
    lon,lat,a=validate_scalar(g)
except (ValueError,KeyError,TypeError) as e:
    st.error(str(e));st.stop()
st.caption(f"{g['kind'].upper()} | {g['variable']} ({g['units']}) "
           f"| {g['source']} | valid {g.get('valid_time')}")
finite=a[np.isfinite(a)]
if not len(finite):st.warning("All cells unavailable");st.stop()
low=st.number_input("Legend minimum",value=float(finite.min()))
high=st.number_input("Legend maximum",value=float(finite.max()+1e-6))
if high<=low:st.error("Maximum must exceed minimum");st.stop()
step=max(1,int(np.ceil(np.sqrt(a.size/12000))))
xx,yy=np.meshgrid(lon[::step],lat[::step])
df=pd.DataFrame({"lon":xx.ravel(),"lat":yy.ravel(),
                 "value":a[::step,::step].ravel()}).dropna()
fig=px.scatter_geo(df,lat="lat",lon="lon",color="value",
                   range_color=[low,high],
                   color_continuous_scale=["#194191","#fab92d"],
                   projection="natural earth",
                   labels={"value":g["units"]})
st.plotly_chart(fig,use_container_width=True)
st.download_button("Google Earth raster KMZ",scalar_kmz(g,low,high),
                   "scalar_overlay.kmz")
st.caption("Map samples are decimated for display. "
           "KMZ uses full grid, linear palette and transparent missing cells.")

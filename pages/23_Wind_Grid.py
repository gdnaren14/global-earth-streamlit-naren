from pathlib import Path
import json
import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components
from grid_tools import make_demo,load_grid,point_samples
from kml_live import points_kml

st.title("Wind field lab")
file=st.file_uploader("Upload validated regular wind grid JSON",type="json")
try:
    grid=make_demo() if file is None else load_grid(file.getvalue())
except (ValueError,KeyError,TypeError) as exc:
    st.error(f"Grid rejected: {exc}")
    st.stop()
st.caption(f"{grid['kind'].upper()} | {grid['source']} | "
           f"Valid {grid.get('valid_time')}")
samples=point_samples(grid)
if samples:
    df=pd.DataFrame(samples)
    fig=px.scatter_geo(df,lat="lat",lon="lon",color="speed",
                       projection="natural earth",color_continuous_scale="Viridis",
                       labels={"speed":"Wind speed (m/s)"})
    st.plotly_chart(fig,use_container_width=True)
root=Path(__file__).resolve().parents[1]
template=(root/"wind_canvas.html").read_text(encoding="utf-8")
payload=json.dumps(grid,allow_nan=False).replace("<","\\u003c")
components.html(template.replace("__GRID_JSON__",payload),height=430)
st.download_button("Google Earth sampled wind KML",
                   points_kml(samples,grid["source"],grid.get("valid_time")),
                   "wind_samples.kml")

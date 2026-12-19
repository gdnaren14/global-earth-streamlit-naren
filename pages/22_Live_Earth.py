from datetime import datetime, timezone
import requests
import pandas as pd
import streamlit as st
import plotly.express as px
from live_data import fetch_point
from kml_live import points_kml

st.title("Live Earth: model point explorer")
st.caption("Point forecasts, not a continuously measured global raster.")
product=st.selectbox("Product",["weather","marine","air"])
lat=st.number_input("Latitude",-90.0,90.0,13.0)
lon=st.number_input("Longitude",-180.0,180.0,80.0)
enabled=st.checkbox("Refresh while this page is open")
@st.cache_data(ttl=900, show_spinner=False)
def cached(product,lat,lon):
    return fetch_point(product,lat,lon)
@st.fragment(run_every=900 if enabled else None)
def display():
    if st.button("Refresh now"):
        cached.clear(product,lat,lon)
    try:
        item=cached(product,lat,lon)
        st.session_state[f"last:{product}:{lat}:{lon}"]=item
        stale=False
    except (requests.RequestException,ValueError,KeyError) as exc:
        item=st.session_state.get(f"last:{product}:{lat}:{lon}")
        if item is None:
            st.error("Data unavailable; try later or check coordinates.")
            return
        stale=True
    st.caption(f"Valid: {item['valid_time']} | fetched: {item['fetched_at']}")
    if stale: st.warning("STALE: showing previous successful response.")
    st.dataframe(pd.DataFrame(item["values"]).T, use_container_width=True)
    fig=px.scatter_geo(lat=[lat],lon=[lon],projection="natural earth")
    st.plotly_chart(fig,use_container_width=True)
    kml=points_kml([{"lat":lat,"lon":lon,"name":product,
                     "description":str(item["values"])}],
                   item["source"],item["valid_time"])
    st.download_button("Google Earth point KML", kml, "live_point.kml")
    st.caption("Source: Open-Meteo and its upstream model providers. "
               "Review provider terms and attribution before public use.")
display()

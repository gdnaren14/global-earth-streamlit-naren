"""Reusable point scalar view; not a continuous raster."""
import streamlit as st
import plotly.express as px
import requests
from live_data import fetch_point
from kml_live import points_kml

@st.cache_data(ttl=900)
def read(product,lat,lon):
    return fetch_point(product,lat,lon)

def show(title,product,var):
    st.title(title)
    lat=st.number_input("Latitude",-90.,90.,13.)
    lon=st.number_input("Longitude",-180.,180.,80.)
    if st.checkbox("Load selected point"):
        try:
            item=read(product,lat,lon)
            result=item["values"][var]
            val=result["value"]
            st.caption(f"{item['source']} | valid {item['valid_time']} | "
                       f"fetched {item['fetched_at']}")
            if val is None:
                st.warning("Value not available at this point.")
                return
            st.metric(title,f"{val} {result['unit']}")
            st.plotly_chart(px.scatter_geo(lat=[lat],lon=[lon]))
            st.download_button("Point KML",points_kml([
                {"lat":lat,"lon":lon,"name":title,
                 "description":f"{val} {result['unit']}"}],
                item["source"],item["valid_time"]), "sample.kml")
        except (ValueError,KeyError,requests.RequestException):
            st.error("Unavailable; check provider and coordinates.")
    st.caption("Point model data; not a global raster or official warning.")

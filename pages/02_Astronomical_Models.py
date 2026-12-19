"""Educational solar geometry; not a high-precision ephemeris."""
from datetime import date
import math
import pandas as pd
import streamlit as st
from kml_live import points_kml
st.title("Astronomical models: annual solar geometry")
year=st.number_input("Year",1900,2100,2026)
day=st.date_input("Selected day",date(int(year),6,21),
                  min_value=date(int(year),1,1),max_value=date(int(year),12,31),
                  key=f"day{year}")
lat=st.slider("Latitude",-90.0,90.0,13.0)
def declination(d):
    n=d.timetuple().tm_yday
    return 23.44*math.sin(2*math.pi*(n-80)/365.2422)
def daylight(phi,dec):
    p,d=map(math.radians,(phi,dec))
    a=math.sin(p)*math.sin(d)
    b=math.cos(p)*math.cos(d)
    if b<1e-12:return 24.0 if a>0 else 0.0
    q=-a/b
    if q<=-1:return 24.0
    if q>=1:return 0.0
    return 24*math.acos(q)/math.pi
days=pd.date_range(f"{year}-01-01",f"{year}-12-31")
values=[declination(d.date()) for d in days]
st.line_chart(pd.DataFrame({"declination (deg)":values},index=days))
st.metric("Geometric daylight (h)",f"{daylight(lat,declination(day)):.2f}")
st.caption("Approximation; no refraction or precision ephemeris.")
st.download_button("KML latitude proxy",points_kml([
    {"lat":declination(day),"lon":0,"name":"Declination along Greenwich"}],
    "Educational declination latitude; not actual subsolar longitude"),
    "declination_proxy.kml")

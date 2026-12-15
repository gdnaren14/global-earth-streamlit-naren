from datetime import datetime, timezone, time
import streamlit as st
import numpy as np
import plotly.graph_objects as go
from astropy.time import Time
from astropy.coordinates import get_sun, ITRS
from astropy.utils import iers
import astropy.units as u
from earth_models import terminator, exports
st.set_page_config(page_title='Earth rotation',layout='wide')
st.title('Earth rotation and illumination')
iers.conf.auto_download=False
D=st.date_input('UTC date'); T=st.time_input('UTC time',time(12))
t=Time(datetime.combine(D,T,tzinfo=timezone.utc))
try:
    sun=get_sun(t).transform_to(ITRS(obstime=t))
    lat=float(sun.spherical.lat.deg); lon=float(sun.spherical.lon.wrap_at(180*u.deg).deg)
    st.metric('Greenwich mean sidereal time (hours)',f'{t.sidereal_time("mean","greenwich").hour:.6f}')
except Exception as e:
    st.error(f'Earth orientation unavailable: {e}'); st.stop()
y,x=terminator(lat,lon)
fig=go.Figure(go.Scattergeo(lat=y,lon=x,mode='lines',name='Geometric terminator'))
fig.add_trace(go.Scattergeo(lat=[lat],lon=[lon],mode='markers',name='Subsolar direction'))
fig.update_geos(projection_type='orthographic',projection_rotation=dict(lat=lat,lon=lon),showland=True,showocean=True)
st.plotly_chart(fig,use_container_width=True)
st.caption('Geometric spherical Earth terminator; no refraction. Sidereal time uses bundled IERS data.')
k,z=exports('Earth rotation',[('Terminator','LineString',list(zip(x,y))),('Subsolar direction','Point',[(lon,lat)])])
st.download_button('KML',k,'rotation.kml'); st.download_button('KMZ',z,'rotation.kmz')

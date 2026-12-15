import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from earth_models import insolation,orbit,exports
st.set_page_config(page_title='Solar radiation',layout='wide')
st.title('Annual solar radiation')
day=st.slider('Day of non-leap year',1,365,172); lat=st.slider('Observer latitude',-90,90,13)
d=np.arange(1,366); dec=23.44*np.sin(2*np.pi*(d-80)/365); r=orbit(d-3)[2]/149597870.7
lats=np.arange(-90,91,5); grid=insolation(lats[:,None],dec[None,:],r[None,:]); values=grid[:,day-1]
st.metric('Daily mean TOA irradiance (W/m²)',f'{insolation(lat,dec[day-1],r[day-1]):.2f}')
f=go.Figure(go.Heatmap(x=d,y=lats,z=grid,colorbar=dict(title='W/m²'))); f.update_layout(xaxis_title='Day of year',yaxis_title='Latitude'); st.plotly_chart(f,use_container_width=True)
lon=np.arange(-180,180,10); xx,yy=np.meshgrid(lon,lats)
g=go.Figure(go.Scattergeo(lon=xx.ravel(),lat=yy.ravel(),mode='markers',marker=dict(color=np.repeat(values,len(lon)),colorscale='Solar',size=5,showscale=True,colorbar=dict(title='W/m²')))); g.update_geos(projection_type='orthographic',showland=True,showocean=True); st.plotly_chart(g,use_container_width=True)
df=pd.DataFrame({'day':d,'declination_deg':dec,'daily_mean_TOA_W_m2':insolation(lat,dec,r)}); st.download_button('Annual CSV',df.to_csv(index=False),'solar.csv')
k,z=exports('Daily mean TOA irradiance',[(f'{y} deg: {val:.2f} W/m2','LineString',[(x,y) for x in range(-180,181,5)]) for y,val in zip(lats,values)]); st.download_button('Latitude bands KML',k,'solar.kml'); st.download_button('Latitude bands KMZ',z,'solar.kmz')
st.caption('Idealized non-leap year, daily mean top-of-atmosphere horizontal irradiance; no clouds, terrain or atmospheric attenuation. KML bands carry numeric labels, not a heatmap.')

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from ocean_models import currents, temperature, exports

st.title('Global Ocean Circulation')
st.warning('Educational schematic currents and synthetic latitude temperature model. Not live ocean data or navigation guidance.')
month=st.slider('Month',1,12,1)
paths=currents(month)
selected=st.multiselect('Ocean currents',list(paths),default=list(paths))
colors={'warm':'red','cold':'blue','seasonal':'green','mixed':'purple'}
fig=go.Figure()
for name in selected:
    kind, points=paths[name]
    lon,lat=zip(*points)
    fig.add_trace(go.Scattergeo(lon=lon,lat=lat,mode='lines+markers',name=name,line=dict(color=colors[kind],width=3),marker=dict(size=[3]*(len(points)-1)+[9])))
fig.update_geos(projection_type=st.selectbox('Projection',['natural earth','orthographic','equirectangular']),showland=True,showocean=True,showcoastlines=True)
st.plotly_chart(fig,use_container_width=True)
st.caption('Larger endpoint marker indicates schematic downstream end. Seasonal reversal is simplified.')
lat=st.slider('Latitude for synthetic temperature',-90,90,13)
df=pd.DataFrame({'month':range(1,13),'synthetic_temperature_C':[temperature(lat,m) for m in range(1,13)]})
st.line_chart(df.set_index('month'))
st.download_button('Annual synthetic temperature CSV',df.to_csv(index=False),'ocean_temperature.csv','text/csv')
kml,kmz=exports(month)
st.download_button('All current paths KML',kml,'ocean.kml','application/vnd.google-earth.kml+xml')
st.download_button('All current paths KMZ',kmz,'ocean.kmz','application/vnd.google-earth.kmz')
st.subheader('Thermohaline circulation')
st.write('Density differences, winds and mixing contribute to ocean overturning. A quantitative 3D model requires salinity, temperature, bathymetry and velocity fields; not implemented here.')

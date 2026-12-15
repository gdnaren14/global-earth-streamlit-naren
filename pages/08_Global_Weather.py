import streamlit as st
import pandas as pd
import plotly.express as px
from weather_models import fields, export
st.title('Global Weather')
st.warning('Synthetic educational fields, not observations or forecasts. Pressure is an idealized sea-level field; terrain is not modeled.')
month=st.slider('Month',1,12,6)
labels={'temperature':'Temperature (C)','pressure':'Pressure (hPa)','humidity':'Humidity (%)','u':'Eastward wind (m/s)','v':'Northward wind (m/s)','speed':'Wind speed (m/s)','direction':'Wind from direction (degrees)','rain':'Precipitation (mm/day)','cloud':'Cloud cover (%)'}
key=st.selectbox('Weather layer',list(labels),format_func=labels.get)
df=pd.DataFrame(fields(month))
projection=st.selectbox('Projection',['orthographic','natural earth','equirectangular'])
fig=px.scatter_geo(df,lat='latitude',lon='longitude',color=key,projection=projection,color_continuous_scale='Turbo',labels=labels)
fig.update_traces(marker=dict(size=5)); fig.update_geos(showcoastlines=True,showland=True,showocean=True); fig.update_layout(height=650)
st.plotly_chart(fig,use_container_width=True)
st.download_button('Download monthly CSV',df.to_csv(index=False),'weather.csv','text/csv')
if st.checkbox('Generate Google Earth exports'):
    kml,kmz=export(month,key)
    st.download_button('Download KML',kml,'weather.kml','application/vnd.google-earth.kml+xml')
    st.download_button('Download KMZ',kmz,'weather.kmz','application/vnd.google-earth.kmz')
st.subheader('Annual latitude sample')
lat=st.slider('Sample latitude',-85,85,15,5)
rows=[]
for m in range(1,13):
    f=pd.DataFrame(fields(m)); rows.append({'month':m,key:f.loc[f.latitude==lat,key].mean()})
if key=='direction': st.info('Annual arithmetic mean of wind direction is not scientifically meaningful; chart omitted.')
else: st.line_chart(pd.DataFrame(rows).set_index('month'))

import calendar
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from monsoon_models import monthly, paths, exports

st.title('Indian Monsoon Circulation')
st.warning('Educational schematic only. No observed winds, rainfall or forecasts.')
month=st.select_slider('Month',options=list(range(1,13)),value=7,format_func=lambda m:calendar.month_name[m])
r=monthly(month)
st.write('Season:',r['season'])
st.metric('Illustrative ITCZ latitude',f"{r['itcz_latitude']:.1f} degrees")
fig=go.Figure()
for name,coords in paths(month).items():
    x,y=zip(*coords)
    fig.add_trace(go.Scattergeo(lon=x,lat=y,mode='lines+markers',name=name,text=['Start']+['']*(len(x)-2)+['End'],line=dict(width=3)))
fig.update_geos(projection_type='equirectangular',lonaxis_range=[30,120],lataxis_range=[-25,40],showland=True,showocean=True,showcountries=True)
st.plotly_chart(fig,use_container_width=True)
st.caption('Paths are schematic; markers follow start-to-end coordinate ordering.')
df=pd.DataFrame([monthly(m) for m in range(1,13)])
st.line_chart(df.set_index('month')[['southwest_index','northeast_index']])
st.caption('Dimensionless illustrative seasonal activity indices, not rainfall measurements.')
st.line_chart(df.set_index('month')['itcz_latitude'])
st.download_button('Annual CSV',df.to_csv(index=False),'monsoon_annual.csv','text/csv')
kml,kmz=exports(month)
st.download_button('Google Earth KML',kml,'monsoon.kml','application/vnd.google-earth.kml+xml')
st.download_button('Google Earth KMZ',kmz,'monsoon.kmz','application/vnd.google-earth.kmz')
st.subheader('Physical context')
st.write('The Western Ghats and Himalayas influence airflow and rainfall. ENSO and the Indian Ocean Dipole can modulate monsoon variability; their effects vary by event and region. This model does not quantify these effects.')

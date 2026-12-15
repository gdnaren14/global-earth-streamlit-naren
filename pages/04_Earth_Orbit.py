import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from earth_models import orbit,exports
st.set_page_config(page_title='Earth orbit',layout='wide')
st.title('Idealized Earth orbit')
d=np.linspace(0,365.256,366); x,y,r,v=orbit(d)
i=st.slider('Days since perihelion',0,365,0)
a,b,dist,speed=orbit(float(i))
st.metric('Earth-Sun distance (km)',f'{dist:,.0f}'); st.metric('Orbital speed (km/s)',f'{speed:.3f}')
f=go.Figure(go.Scatter(x=x/1e6,y=y/1e6,name='Orbit'))
f.add_trace(go.Scatter(x=[0,a/1e6],y=[0,b/1e6],mode='markers',text=['Sun','Earth'],name='Positions'))
f.update_yaxes(scaleanchor='x',scaleratio=1); f.update_layout(xaxis_title='Million km',yaxis_title='Million km')
st.plotly_chart(f,use_container_width=True)
df=pd.DataFrame({'days_since_perihelion':d,'distance_km':r,'speed_km_s':v}); st.line_chart(df.set_index('days_since_perihelion')['distance_km']); st.download_button('Annual orbit CSV',df.to_csv(index=False),'orbit.csv')
st.caption('Two-body approximation, not a dated JPL ephemeris. Google Earth export is a reference marker, not a heliocentric orbit.')
k,z=exports('Orbit reference',[('Earth reference at equator','Point',[(0,0)])]); st.download_button('Reference KML',k,'orbit_reference.kml'); st.download_button('Reference KMZ',z,'orbit_reference.kmz')

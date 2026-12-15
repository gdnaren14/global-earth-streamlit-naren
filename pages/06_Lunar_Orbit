from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datetime import date
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from astropy.time import Time
from astropy.coordinates import ITRS
from astropy.utils import iers
import astropy.units as u
from lunar_models import lunar_state,phase_name,tidal_potential,kml_export
st.set_page_config(page_title='Lunar Orbit',layout='wide')
iers.conf.auto_download=False
iers.conf.iers_degraded_accuracy='error'
st.title('Lunar orbit and tidal potential')
day=st.sidebar.date_input('UTC date',date(2024,1,1),min_value=date(1980,1,1),max_value=date(2050,12,31))
year=st.sidebar.number_input('Annual year',1980,2050,day.year)
t=Time(str(day)+'T12:00:00',scale='utc')
moon,sun,angle,lit,r=lunar_state(t)
a,b,c=st.columns(3); a.metric('Phase',phase_name(angle)); b.metric('Illuminated fraction',f'{lit:.2%}'); c.metric('Distance',f'{r:,.0f} km')
st.write(f'Approximate phase age: {angle/360*29.53059:.2f} days')
@st.cache_data
def annual(year):
    dates=pd.date_range(f'{year}-01-01',f'{year}-12-31'); times=Time([str(d.date())+'T12:00:00' for d in dates]); m,s,a,f,r=lunar_state(times)
    return pd.DataFrame({'date':dates,'distance_km':r,'illumination':f,'phase_deg':a,'phase':[phase_name(x) for x in a]})
df=annual(int(year)); st.line_chart(df.set_index('date')['distance_km']); st.line_chart(df.set_index('date')['illumination'])
st.write('Daily sampled minimum and maximum distance (not exact apsis times):',df.distance_km.min(),df.distance_km.max())
st.download_button('Annual lunar CSV',df.to_csv(index=False),f'lunar_{year}.csv','text/csv')
try:
    def earth_direction(body):
        p=body.transform_to(ITRS(obstime=t)).spherical
        return float(p.lat.deg),float(p.lon.wrap_at(180*u.deg).deg)
    ml,mo=earth_direction(moon); sl,so=earth_direction(sun)
    lat,lon=np.meshgrid(np.arange(-90,91,5),np.arange(-180,180,5),indexing='ij')
    q=tidal_potential(lat,lon,ml,mo,r*1000,4.9048695e12)+tidal_potential(lat,lon,sl,so,sun.distance.to_value(u.m),1.3271244e20)
    fig=go.Figure(go.Scattergeo(lat=lat.ravel(),lon=lon.ravel(),mode='markers',marker=dict(size=5,color=q.ravel(),colorscale='RdBu',colorbar=dict(title='m2/s2'))))
    fig.add_trace(go.Scattergeo(lat=[ml,sl],lon=[mo,so],text=['Submoon direction','Subsolar direction'],mode='markers+text',marker=dict(size=12)))
    fig.update_geos(projection_type='orthographic',projection_rotation=dict(lat=ml,lon=mo),showland=True,showocean=True)
    fig.update_layout(height=650); st.plotly_chart(fig,use_container_width=True)
    kml,kmz=kml_export([('Submoon direction',ml,mo),('Subsolar direction',sl,so)])
    st.download_button('Google Earth KML',kml,'lunar.kml'); st.download_button('Google Earth KMZ',kmz,'lunar.kmz')
except Exception as exc:
    st.warning(f'Earth orientation unavailable: {exc}')
st.caption('Built-in Astropy ephemeris; bundled IERS data. Tidal potential is a degree-two idealization, not tide height. KML exports geographic directions only, not the space orbit.')

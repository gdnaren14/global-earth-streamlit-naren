"""CPU-friendly equirectangular map rendering."""
import numpy as np
import plotly.graph_objects as go
from .render import SCALES,coastline

def display_map(s):
    lo,hi,pal=SCALES[s.field]
    step=max(1,int(np.ceil(np.sqrt(s.values.size/130_000))))
    fig=go.Figure(go.Heatmap(
      x=s.lon[::step],y=s.lat[::step],z=s.values[::step,::step],
      zmin=lo,zmax=hi,colorscale=[[i/(len(pal)-1),c] for i,c in enumerate(pal)],
      colorbar={"title":s.meta["units"],"thickness":16},
      hovertemplate="Lon %{x:.2f}° | Lat %{y:.2f}°<br>%{z:.2f} "+s.meta["units"]+"<extra></extra>",
      connectgaps=False,hoverongaps=False))
    xs=[];ys=[]
    for line in coastline():
        prev=None
        for x,y,*_ in line:
            if prev is not None and abs(x-prev)>180:xs.append(None);ys.append(None)
            xs.append(x);ys.append(y);prev=x
        xs.append(None);ys.append(None)
    if xs:
        fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line={"color":"#c2d5de","width":0.7},hoverinfo="skip",showlegend=False))
    fig.update_layout(height=520,margin={"l":28,"r":28,"t":12,"b":34},paper_bgcolor="#101b2d",
      plot_bgcolor="#101b2d",font={"color":"#dfebf2"},dragmode="zoom",
      xaxis={"range":[-180,180],"title":"Longitude (°E)","dtick":60,"gridcolor":"#263a4b"},
      yaxis={"range":[-90,90],"title":"Latitude (°N)","dtick":30,"scaleanchor":"x","scaleratio":1,"gridcolor":"#263a4b"})
    return fig


"""CPU-compatible scientific plotting, exact-time KMZ exports."""
import io,json,math,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from .wave_swell import LABELS,unit,direction_to_vector,validate
HEIGHT=["#142c4a","#20598b","#1ca0ae","#7ed6ab","#f1d46a","#f8834c","#b52d5b"]
PERIOD=["#142c4a","#336da1","#2ea9aa","#8dd5bc","#e5da7c","#ef8a5b","#c33b7e"]
DIRECTION=["#456fd8","#28b6af","#efd266","#e17458","#456fd8"]
REGIONS={"Global":((-180,180),(-90,90)),"Indian Ocean":((20,125),(-55,32)),"India and Sri Lanka":((58,100),(-2,28)),"Arabian Sea":((43,80),(0,28)),"Bay of Bengal":((77,100),(0,25)),"Atlantic":((-100,25),(-60,65)),"Western Pacific":((100,180),(-35,60))}
def scale(k):
    if k.endswith("direction"):return 0,360,DIRECTION
    if k.endswith("period"):return 0,30,PERIOD
    return 0,15,HEIGHT
def colorscale(k):
    p=scale(k)[2];return [[i/(len(p)-1),c] for i,c in enumerate(p)]
def coastlines():
    p=Path(__file__).parent/"wave_swell_assets"/"coastline.geojson"
    if not p.exists():return []
    lines=[]
    for f in json.loads(p.read_text())["features"]:
        g=f["geometry"];ls=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []
        for l in ls:
            seg=[]
            for x,y,*_ in l:
                if seg and abs(x-seg[-1][0])>180:lines.append(seg);seg=[]
                seg.append((x,y))
            if seg:lines.append(seg)
    return lines
def plot(frames,lead,k,region,animate=False):
    import plotly.graph_objects as go
    x,y,f,m=frames[lead];xr,yr=REGIONS[region];lo,hi,_=scale(k)
    # Crop region before rendering, preserve coordinate cells and masks.
    xi=(x>=xr[0])&(x<=xr[1]);yi=(y>=yr[0])&(y<=yr[1]);z=lambda data:data[np.ix_(yi,xi)]
    heat=go.Heatmap(x=x[xi],y=y[yi],z=z(f[k]),zmin=lo,zmax=hi,colorscale=colorscale(k),hoverongaps=False,
        hovertemplate="Lon %{x:.1f}° · Lat %{y:.1f}°<br>%{z:.2f} "+unit(k)+"<extra></extra>",colorbar=dict(title=unit(k),thickness=15))
    fig=go.Figure(heat);cx=[];cy=[]
    for line in coastlines():cx.extend([a for a,b in line]+[None]);cy.extend([b for a,b in line]+[None])
    fig.add_trace(go.Scatter(x=cx,y=cy,mode="lines",line=dict(color="#c3d8e7",width=.8),hoverinfo="skip",showlegend=False))
    if k.endswith("direction") and not animate:
        step=max(1,round((10 if region=="Global" else 3)/m["resolution_deg"]));a,b=direction_to_vector(f[k]);xs=[];ys=[]
        for j in range(0,len(y),step):
            if not yi[j] or abs(y[j])>80:continue
            for i in range(0,len(x),step):
                if not xi[i] or not np.isfinite(a[j,i]):continue
                lon,lat=float(x[i]),float(y[j]);length=.34*step*m["resolution_deg"]
                dx=length*a[j,i]/max(.2,math.cos(math.radians(lat)));dy=length*b[j,i]
                ex,ey=lon+dx,lat+dy
                if not -180<ex<180:continue
                xs.extend([lon,ex,None]);ys.extend([lat,ey,None]);ang=math.atan2(dy,dx)
                for sign in (-1,1):
                    hx=ex-length*.33*math.cos(ang+sign*.55);hy=ey-length*.33*math.sin(ang+sign*.55)
                    if -180<hx<180:xs.extend([ex,hx,None]);ys.extend([ey,hy,None])
        fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",name="Wave propagation toward",line=dict(color="#f7f9fd",width=1),hoverinfo="skip"))
    fig.update_layout(height=580,margin=dict(l=25,r=25,t=40,b=35),paper_bgcolor="#101b2d",plot_bgcolor="#101b2d",font=dict(color="#d9e7f2"),title=dict(text=f"{LABELS[k]} · {m['valid_time']}",font=dict(size=15)),xaxis=dict(range=xr,title="Longitude °E",gridcolor="#253a4c"),yaxis=dict(range=yr,title="Latitude °N",gridcolor="#253a4c",scaleanchor="x",scaleratio=1))
    if animate and len(frames)>1:
        frames_sorted=list(sorted(frames))
        fig.frames=[go.Frame(name=str(i),data=[go.Heatmap(z=z(frames[i][2][k]))],traces=[0],layout=go.Layout(title_text=f"{LABELS[k]} · {frames[i][3]['valid_time']}")) for i in frames_sorted]
        fig.update_layout(height=650,margin=dict(l=25,r=25,t=62,b=65),
          updatemenus=[dict(type="buttons",direction="left",x=0,y=1.07,buttons=[dict(label="Play",method="animate",args=[None,{"frame":{"duration":1100,"redraw":True},"transition":{"duration":0},"fromcurrent":True}]),dict(label="Pause",method="animate",args=[[None],{"mode":"immediate","frame":{"duration":0,"redraw":False}}])])],
          sliders=[dict(active=frames_sorted.index(lead),currentvalue=dict(prefix="Lead: "),steps=[dict(label=f"+{i}h",method="animate",args=[[str(i)],{"mode":"immediate","frame":{"duration":0,"redraw":True},"transition":{"duration":0}}]) for i in frames_sorted])])
    return fig
def probe(bundle,lat,lon):
    x,y,fields,_=bundle
    if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError("Invalid point")
    j=int(np.argmin(np.abs(y-lat)));i=int(np.argmin(np.abs(((x-lon+180)%360)-180)))
    return float(y[j]),float(x[i]),{k:float(v[j,i]) if np.isfinite(v[j,i]) else None for k,v in fields.items()}
NS="http://www.opengis.net/kml/2.2";ET.register_namespace("",NS)
def node(p,key,value=None,attrs=None):
    e=ET.SubElement(p,"{"+NS+"}"+key,attrs or {})
    if value is not None:e.text=str(value)
    return e
def rgba(v,k):
    lo,hi,p=scale(k);pal=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in p])
    f=np.isfinite(v);q=np.clip(np.where(f,(v-lo)/(hi-lo),0),0,1)
    rgb=np.stack([np.interp(q,np.linspace(0,1,len(p)),pal[:,i]) for i in range(3)],axis=-1)
    img=np.empty(v.shape+(4,),np.uint8);img[:,:,:3]=np.rint(rgb).astype(np.uint8);img[:,:,3]=np.where(f,230,0);return img[::-1].copy()
def png(a):
    b=io.BytesIO();Image.fromarray(a,"RGBA").save(b,format="PNG");return b.getvalue()
def legend(k):
    image=Image.new("RGBA",(460,95),(16,27,45,240));d=ImageDraw.Draw(image);lo,hi,p=scale(k)
    d.text((12,9),LABELS[k].replace("°","deg")+" ("+unit(k).replace("°","deg")+")",fill="white")
    band=rgba(np.tile(np.linspace(lo,hi,430),(18,1)),k);image.paste(Image.fromarray(band), (12,31))
    for i in range(5):
        a=lo+i*(hi-lo)/4
        d.text((12+i*101,53),f"{a:g}",fill="white")
    d.text((12,75),"NOAA GFS-Wave | Model values, not warnings",fill="white")
    b=io.BytesIO();image.save(b,format="PNG");return b.getvalue()
def kmz(frames,k):
    if not frames:raise ValueError("No frames")
    root=ET.Element("{"+NS+"}kml");doc=node(root,"Document");node(doc,"name",LABELS[k]);node(doc,"description","NOAA NCEP GFS-Wave model, native 0.25°; nearest-source display grid. Missing data transparent. This is not a navigation or hazard warning product.")
    images={}
    for lead,bundle in sorted(frames.items()):
        x,y,fields,m=bundle;validate(fields,m,x,y);img=rgba(fields[k],k)
        folder=node(doc,"Folder");node(folder,"name",f"+{lead}h | {m['valid_time']}")
        for part,left,right,west,east in (("west",0,len(x)//2,-180,0),("east",len(x)//2,len(x),0,180)):
            name=f"f{lead:03}_{part}.png";images[name]=png(img[:,left:right])
            o=node(folder,"GroundOverlay");node(o,"name",LABELS[k]+" "+part);node(o,"description",f"Run {m['run_time']} | valid {m['valid_time']} | {m['resolution_deg']}° | {m['source_url']} | scale {scale(k)[:2]} {unit(k)}")
            node(node(o,"TimeStamp"),"when",m["valid_time"]);node(node(o,"Icon"),"href",name)
            box=node(o,"LatLonBox")
            for key,value in (("north",90),("south",-90),("east",east),("west",west)):node(box,key,value)
    so=node(doc,"ScreenOverlay");node(so,"name","Legend");node(node(so,"Icon"),"href","legend.png")
    node(so,"overlayXY",attrs={"x":"0","y":"0","xunits":"fraction","yunits":"fraction"})
    node(so,"screenXY",attrs={"x":"15","y":"15","xunits":"pixels","yunits":"pixels"})
    node(so,"size",attrs={"x":"460","y":"95","xunits":"pixels","yunits":"pixels"})
    images["legend.png"]=legend(k)
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",ET.tostring(root,encoding="utf-8",xml_declaration=True))
        for name,image in images.items():z.writestr(name,image)
    return out.getvalue()

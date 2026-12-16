"""CPU map and globe rendering, explicit scales; missing cells are transparent."""
import numpy as np
from PIL import Image,ImageDraw
from .geophys_models import sample

PALETTES={
"thermal":[[20,37,81],[24,102,160],[40,180,165],[240,223,86],[185,53,45]],
"aurora":[[22,34,52],[19,91,75],[27,174,98],[211,241,99],[255,248,194]],
"diverging":[[26,51,126],[48,132,192],[240,239,225],[232,128,63],[160,34,45]],
"relief":[[19,39,100],[50,130,196],[198,230,242],[25,110,57],[158,120,79],[248,247,241]],
}
def limits(grid,style="thermal",bounds=None):
    if bounds is not None:a,b=map(float,bounds)
    else:
        v=grid.values[np.isfinite(grid.values)]
        if not v.size:raise ValueError("No finite values")
        a,b=float(v.min()),float(v.max())
        if a==b:a,b=a-.5,b+.5
    if not np.isfinite([a,b]).all() or not a<b:raise ValueError("Invalid scale")
    return a,b

def colorize(values,scale,style="thermal"):
    a,b=scale;p=np.asarray(PALETTES[style],float);mask=np.isfinite(values)
    if style=="relief":
        xp=[a,a*.5,0,0.01,b*.5,b]
        if not a<0<b:raise ValueError("Relief scale must straddle sea level")
    else:xp=np.linspace(a,b,len(p))
    v=np.where(mask,values,a)
    rgba=np.zeros((*v.shape,4),np.uint8)
    for k in range(3):rgba[...,k]=np.interp(v,xp,p[:,k]).astype(np.uint8)
    rgba[...,3]=np.where(mask,255,0)
    return rgba

def map_rgba(grid,scale,style="thermal",width=720):
    if not isinstance(width,int) or width<180 or width>1440 or width%2:raise ValueError("Invalid raster resolution")
    h=width//2;lon=np.linspace(-180+180/width,180-180/width,width)
    lat=np.linspace(90-90/h,-90+90/h,h)
    return Image.fromarray(colorize(sample(grid,lon[None,:],lat[:,None]),scale,style),"RGBA")

def globe_rgba(grid,scale,style="thermal",lon=0,lat=0,size=500):
    if not -180<=lon<=180 or not -90<=lat<=90 or not 100<=size<=1000:raise ValueError("Invalid globe view")
    p=(np.arange(size)+.5-size/2)/(size/2)
    x,y=np.meshgrid(p,-p);rho=x*x+y*y;inside=rho<=1
    zz=np.sqrt(np.maximum(0,1-rho));a,b=np.deg2rad([lon,lat])
    la=np.arcsin(np.clip(y*np.cos(b)+zz*np.sin(b),-1,1))
    lo=a+np.arctan2(x,zz*np.cos(b)-y*np.sin(b))
    rgba=colorize(sample(grid,np.rad2deg(lo),np.rad2deg(la)),scale,style)
    rgba[...,3]=np.where(inside,rgba[...,3],0)
    return Image.fromarray(rgba,"RGBA")

def legend_png(title,unit,scale,style):
    im=Image.new("RGBA",(380,78),(14,24,40,235));d=ImageDraw.Draw(im)
    d.text((10,7),title[:56],fill="white")
    a,b=scale
    arr=colorize(np.tile(np.linspace(a,b,340),(12,1)),scale,style)
    im.alpha_composite(Image.fromarray(arr,"RGBA"),(20,31))
    d.text((20,47),f"{a:.3g}",fill="white")
    d.text((290,47),f"{b:.3g}",fill="white")
    d.text((145,61),unit,fill="white")
    return im

def line_png(title,x,y,xlabel,ylabel,subtitle="",gap=None):
    """Simple nongeographic chart for KML ScreenOverlay."""
    x=np.asarray(x,float);y=np.asarray(y,float);valid=np.isfinite(x)&np.isfinite(y)
    if not valid.any():raise ValueError("No finite series")
    im=Image.new("RGBA",(650,290),(14,24,40,240));d=ImageDraw.Draw(im)
    d.text((16,10),title[:90],fill="white");d.text((16,30),subtitle[:105],fill="#b8c9df")
    xmin,xmax=float(x[valid].min()),float(x[valid].max());ymin,ymax=float(y[valid].min()),float(y[valid].max())
    if xmin==xmax:xmin-=.5;xmax+=.5
    if ymin==ymax:ymin-=.5;ymax+=.5
    left,top,right,bottom=65,60,625,240
    for i in range(5):
        yy=top+(bottom-top)*i/4;d.line((left,yy,right,yy),fill="#324159")
        d.text((3,int(yy)-5),f"{ymax-i*(ymax-ymin)/4:.3g}",fill="white")
    d.line((left,top,left,bottom,right,bottom),fill="white")
    prev=None;lastx=None
    for a,b,ok in zip(x,y,valid):
        if not ok:prev=None;lastx=None;continue
        p=(left+(a-xmin)/(xmax-xmin)*(right-left),bottom-(b-ymin)/(ymax-ymin)*(bottom-top))
        if prev is not None and (gap is None or a-lastx<=gap):d.line([prev,p],fill="#64d9ad",width=2)
        d.ellipse((p[0]-1,p[1]-1,p[0]+1,p[1]+1),fill="#64d9ad")
        prev,lastx=p,a
    d.text((left,246),f"{xmin:.3g}",fill="white");d.text((right-55,246),f"{xmax:.3g}",fill="white")
    d.text((210,265),xlabel,fill="white");d.text((76,44),ylabel,fill="white")
    return im

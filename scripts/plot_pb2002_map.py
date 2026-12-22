"""Actual PB2002 geodata coordinate map; requires Pillow. Run as module from root."""
from PIL import Image,ImageDraw,ImageFont
from live_engine.seismic_v10a.providers import bundled_plates,ROOT
from live_engine.seismic_v10a.core import TOWNS
W,H=1500,1150
im=Image.new("RGB",(W,H),"#10212c")
d=ImageDraw.Draw(im)
f="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
b="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def text(x,y,s,n=23,color="#e0eaf0",bold=False):
    d.text((x,y),s,font=ImageFont.truetype(b if bold else f,n),fill=color)
text(55,35,"South Asia • major tectonic plate boundaries",42,bold=True)
text(55,91,"Published PB2002 model (Bird, 2003) • coordinate map • not local fault mapping",25,"#b7cad3")
# Render clipped plot on a separate image.
left,top,width,height=125,170,1200,850
plot=Image.new("RGB",(width,height),"#182e3a")
g=ImageDraw.Draw(plot)
def xy(lon,lat): return ((lon-55)/50*width, (45-lat)/45*height)
for lon in range(55,106,5):
    x,_=xy(lon,0);g.line((x,0,x,height),fill="#36505e",width=1)
    if lon<105:text(left+x-17,top+height+10,f"{lon}°E",19,"#a9bec9")
for lat in range(0,46,5):
    _,y=xy(55,lat);g.line((0,y,width,y),fill="#36505e",width=1);text(55,top+y-11,f"{lat}°N",19,"#a9bec9")
for name,coords in bundled_plates():
    for (x1,y1),(x2,y2) in zip(coords,coords[1:]):
        if abs(x1-x2)>180:continue
        g.line([xy(x1,y1),xy(x2,y2)],fill="#ff8b79",width=4)
x,y=xy(75.85,13.1)
g.ellipse((x-12,y-12,x+12,y+12),fill="#4ee4c5",outline="white",width=2)
g.line([(x+10,y),(x+90,y-32)],fill="#4ee4c5",width=2)
g.text((x+95,y-48),"Western Karnataka",font=ImageFont.truetype(b,22),fill="#8cf5de")
g.text(xy(67,21),"INDIAN PLATE",font=ImageFont.truetype(b,26),fill="#92cace")
g.text(xy(72,42),"EURASIAN REGION",font=ImageFont.truetype(b,25),fill="#92cace")
im.paste(plot,(left,top));d.rectangle((left,top,left+width,top+height),outline="#87a3ad",width=2)
d.line([(70,1094),(118,1094)],fill="#ff8b79",width=5);text(130,1080,"Model plate boundary",22)
d.ellipse((445,1083,467,1105),fill="#4ee4c5");text(481,1080,"Regional town cluster",22)
text(850,1080,"Source: Bird (2003); fraxen • ODC-BY 1.0",19,"#aec5d0")
im.save(ROOT/"data/seismic/assets/south_asia_plate_boundaries.png")

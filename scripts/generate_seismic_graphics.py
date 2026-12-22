"""Generate original conceptual illustrations (not GIS data). Requires Pillow."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
OUT=Path(__file__).resolve().parents[1]/"data/seismic/assets"
OUT.mkdir(parents=True,exist_ok=True)
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(n,b=False): return ImageFont.truetype(BOLD if b else FONT,n)
def txt(d,xy,s,n=25,c="#eaf2f7",b=False): d.text(xy,s,font=font(n,b),fill=c)
def panel():
    im=Image.new("RGB",(1500,860),"#101f2c")
    return im,ImageDraw.Draw(im)
def arrow(d,a,b,c="#76dccc",w=8):
    import math
    d.line([a,b],fill=c,width=w)
    ang=math.atan2(b[1]-a[1],b[0]-a[0])
    pts=[b,(b[0]-24*math.cos(ang-.5),b[1]-24*math.sin(ang-.5)),(b[0]-24*math.cos(ang+.5),b[1]-24*math.sin(ang+.5))]
    d.polygon(pts,fill=c)
im,d=panel()
txt(d,(54,42),"Where Karnataka sits in the Indian Plate",44,b=True)
txt(d,(55,105),"Conceptual orientation • not a georeferenced tectonic map",25,"#9eb3c2")
d.rounded_rectangle((90,185,1060,747),radius=24,fill="#1b3546",outline="#5d7f8a",width=3)
d.rounded_rectangle((158,244,980,327),radius=15,fill="#814b52")
txt(d,(185,257),"Himalayan collision zone (north)",31,b=True)
txt(d,(185,294),"Indian–Eurasian plate boundary",21)
d.rounded_rectangle((158,366,980,708),radius=18,fill="#264e55",outline="#52b6a7",width=3)
txt(d,(195,389),"INDIAN PLATE INTERIOR",30,"#a4efe0",True)
d.rounded_rectangle((213,476,924,659),radius=16,fill="#344838",outline="#bcc686",width=3)
txt(d,(246,495),"Western Karnataka",30,"#e9edc1",True)
for y,s in [(545,"Chikkamagaluru"),(579,"Hassan"),(613,"Sakleshpur")]:
    d.ellipse((250,y+7,263,y+20),fill="#eccb77");txt(d,(281,y),s,23)
txt(d,(550,548),"Ancient crust",23,"#e9edc1",True)
txt(d,(550,581),"Western Ghats",23,"#e9edc1")
txt(d,(550,614),"Local geology / faults",23,"#e9edc1")
arrow(d,(570,365),(570,334))
d.rounded_rectangle((1110,242,1445,706),radius=20,fill="#5a3b4a",outline="#c8797a",width=3)
txt(d,(1137,260),"EAST / NE",24,"#ffd5c9",True)
txt(d,(1137,325),"Indo–Burma",28,b=True)
txt(d,(1137,362),"boundary",28,b=True)
txt(d,(1137,422),"Andaman",24)
txt(d,(1137,456),"subduction region",24)
arrow(d,(980,443),(1098,443),"#f0bc91")
txt(d,(55,791),"No major present-day plate boundary is drawn through these towns. Actual geometry: USGS layer in the app.",21,"#a9c1ce")
im.save(OUT/"tectonic_context.png")
im,d=panel()
txt(d,(54,42),"How an intraplate earthquake can occur",44,b=True)
txt(d,(55,105),"Educational cross-section • not a mapped Karnataka fault or measured depth profile",24,"#9eb3c2")
d.polygon([(60,350),(160,315),(290,350),(420,255),(520,287),(630,350),(775,332),(900,355),(1060,313),(1440,350),(1440,720),(60,720)],fill="#8b7655")
d.polygon([(60,455),(1440,455),(1440,720),(60,720)],fill="#66554b")
d.polygon([(60,615),(1440,615),(1440,720),(60,720)],fill="#514d60")
d.line([(60,455),(1440,455)],fill="#a88f71",width=4)
d.line([(925,350),(814,445),(666,588),(542,720)],fill="#ee9788",width=9)
txt(d,(92,370),"Continental crust",25,"#fff3dc",True)
txt(d,(92,485),"Ancient rocks",26,"#edd1af")
txt(d,(92,650),"Deeper crust",26,"#ecd7ed")
# Source and stylized wavefront segments
for r in (44,84,126,170):
    d.arc((665-r,588-r,665+r,588+r),195,340,fill="#ffda91",width=4)
d.ellipse((653,576,677,600),fill="#ffe1a0")
d.line([(680,585),(1025,560)],fill="#ffda91",width=3)
txt(d,(1037,539),"Illustrative focus",25,"#ffe6a4",True)
d.line([(845,422),(1030,411)],fill="#ffb8ae",width=3)
txt(d,(1042,392),"Conceptual fracture",22,"#ffc7ba",True)
d.line([(665,588),(665,346)],fill="#f4d5a0",width=2)
d.ellipse((656,336,674,354),fill="#f4d5a0")
txt(d,(689,304),"Epicentre",24,"#ffedbf",True)
# Station instrument
d.rectangle((1095,292,1134,334),fill="#ddeff3",outline="#213443",width=3)
d.line([(1102,313),(1110,313),(1114,301),(1121,326),(1128,313)],fill="#3a6e7d",width=3)
txt(d,(1170,252),"Seismic station",24,"#d3edf4",True)
txt(d,(55,788),"Local fractures may reactivate under stress. Identifying the actual source requires observations and analysis.",22,"#a9c1ce")
im.save(OUT/"intraplate_cross_section.png")

from math import sin,cos,asin,radians,degrees
def elevation(lat,dec,hour_angle=0):
    if abs(lat)>90 or abs(dec)>90: raise ValueError('angle')
    p,d,h=map(radians,(lat,dec,hour_angle))
    return degrees(asin(max(-1,min(1,sin(p)*sin(d)+cos(p)*cos(d)*cos(h)))))

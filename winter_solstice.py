from math import tan,acos,radians,pi,sin,cos
def sunset_angle(lat,dec):
    if abs(lat)>90 or abs(dec)>=90: raise ValueError('angle')
    x=-tan(radians(lat))*tan(radians(dec))
    return acos(max(-1,min(1,x)))
def daylight(lat,dec=-23.44):
    return 24*sunset_angle(lat,dec)/pi
def daily_radiation(lat,dec,solar_constant=1361):
    h=sunset_angle(lat,dec); p,d=map(radians,(lat,dec))
    return max(0,solar_constant/pi*(h*sin(p)*sin(d)+cos(p)*cos(d)*sin(h)))

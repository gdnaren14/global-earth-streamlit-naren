from math import sin, radians
from earth_rotation import OMEGA
def coriolis(lat):
    if not -90 <= lat <= 90: raise ValueError('latitude')
    return 2*OMEGA*sin(radians(lat))
def acceleration(lat,u,v):
    f=coriolis(lat)
    return f*v,-f*u

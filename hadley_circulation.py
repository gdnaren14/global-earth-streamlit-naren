from math import sin,pi
def idealized_streamfunction(lat,amplitude=1):
    if abs(lat)>90: raise ValueError('latitude')
    return amplitude*sin(pi*lat/30) if abs(lat)<30 else 0.0

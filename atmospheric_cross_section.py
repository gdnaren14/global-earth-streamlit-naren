from kml_core import line
def section(p,lon=80):
    for lat in range(-80,81,10):line(p,f'{lat} deg',[(lon,lat,1000),(lon,lat,300000)],'66888888')

from solar_declination import declination
def idealized_latitude(day,scale=0.5):
    if not 0<=scale<=1: raise ValueError('scale')
    return scale*declination(day)

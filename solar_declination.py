from math import sin, pi
def declination(day):
    if not 1 <= day <= 366: raise ValueError('day')
    return 23.44*sin(2*pi*(day-81)/365.2422)

from cyclone_track import track
import math

def pressure_rates(points):
    p=track(points)
    valid=lambda x: x is not None and math.isfinite(x) and x>0
    return [(b.time,(b.pressure-a.pressure)/((b.time-a.time).total_seconds()/3600)) for a,b in zip(p,p[1:]) if valid(a.pressure) and valid(b.pressure)]

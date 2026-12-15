import math
def loop(lon,a,b,height,reverse=False):
    # Starts at equatorward boundary, rises, moves poleward aloft.
    # Use an ellipse in latitude-height space, starting at equatorward midpoint.
    pts=[(lon,(a+b)/2-(b-a)/2*math.cos(t*math.tau/120),1000+height*(1+math.sin(t*math.tau/120))/2) for t in range(121)]
    return pts[::-1] if reverse else pts

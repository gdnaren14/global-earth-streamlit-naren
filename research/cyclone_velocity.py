from cyclone_track import track,distance

def velocities(points):
    p=track(points)
    return [(b.time,distance(a,b)/((b.time-a.time).total_seconds()/3600)) for a,b in zip(p,p[1:])]

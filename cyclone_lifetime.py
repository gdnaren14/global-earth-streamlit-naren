from cyclone_track import track,distance

def summary(points):
    p=track(points)
    return {'observed_hours': (p[-1].time-p[0].time).total_seconds()/3600 if p else None,'track_km':sum(distance(a,b) for a,b in zip(p,p[1:])),'observations':len(p)}

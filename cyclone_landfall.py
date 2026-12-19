from cyclone_track import track

def crossing_windows(points):
    """Candidate sea-to-land intervals from externally supplied land mask."""
    p=track(points)
    return [(a.time,b.time) for a,b in zip(p,p[1:]) if a.land is False and b.land is True]

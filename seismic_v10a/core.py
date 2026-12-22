"""Pure scientific functions; no third-party dependencies."""
import math
from datetime import datetime, timezone, timedelta

UTC = timezone.utc
IST = timezone(timedelta(hours=5, minutes=30))
REGION = (13.10, 75.85)
TOWNS = {"Chikkamagaluru": (13.325246, 75.792399),
         "Hassan": (13.003512, 76.100339), "Sakleshpur": (12.9434, 75.7862)}
R = 6371.0088

def number(x):
    if isinstance(x, bool):
        raise ValueError("Boolean is not a measurement")
    x = float(x)
    if not math.isfinite(x):
        raise ValueError("Nonfinite measurement")
    return x

def iso(t):
    return t.astimezone(UTC).isoformat().replace("+00:00", "Z")

def timestamp(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return dt.astimezone(UTC)

def distance(a, b):
    p, q = map(math.radians, (a[0], b[0]))
    d = math.radians(b[0] - a[0])
    l = math.radians(b[1] - a[1])
    h = math.sin(d/2)**2 + math.cos(p)*math.cos(q)*math.sin(l/2)**2
    return 2 * R * math.asin(math.sqrt(min(1, max(0, h))))

def magnitude_ml(amplitude_mm, reference_mm, station_correction=0):
    """A and A0 must be compatible Wood-Anderson-equivalent zero-to-peak mm.
    station_correction must come from a validated regional calibration.
    """
    a, b, c = map(number, (amplitude_mm, reference_mm, station_correction))
    if a <= 0 or b <= 0:
        raise ValueError("Positive calibrated amplitudes required")
    return math.log10(a) - math.log10(b) + c

def magnitude_mw(moment_nm):
    m = number(moment_nm)
    if m <= 0:
        raise ValueError("Seismic moment must be positive")
    return (2/3) * (math.log10(m) - 9.1)

def relative_amplitude(m1, m2):
    return 10 ** (number(m2) - number(m1))

def cell_area(south, west, step):
    north = south + step
    if not (-90 <= south < north <= 90 and step > 0 and step <= 360):
        raise ValueError("Invalid cell")
    return R**2 * math.radians(step) * (math.sin(math.radians(north))-math.sin(math.radians(south)))

def density(events, step=0.25):
    """Only occupied grid cells. No zero-filled inference beyond selected events."""
    if step not in (0.1, 0.25, 0.5, 1.0, 10.0):
        raise ValueError("Unsupported resolution")
    counts = {}
    for e in events:
        i = min(round(180/step)-1, math.floor((e["lat"]+90)/step))
        j = min(round(360/step)-1, math.floor((e["lon"]+180)/step))
        counts[i,j] = counts.get((i,j),0)+1
    return [{"south": round(-90+i*step,8), "west": round(-180+j*step,8),
             "step": step, "count": n,
             "per_million_km2": n*1e6/cell_area(-90+i*step,-180+j*step,step)}
            for (i,j),n in sorted(counts.items())]

def bounds(window, now):
    if window == "Today (IST)":
        start = now.astimezone(IST).replace(hour=0,minute=0,second=0,microsecond=0)
    else:
        start = now - timedelta(days={"Past 24 hours":1,"Past 7 days":7,"Past 30 days":30}[window])
    return start.astimezone(UTC), now.astimezone(UTC)

def select(events, center, radius, start, end, minimum=None):
    chosen = []
    for e in events:
        dt = timestamp(e["time_utc"])
        if not start <= dt <= end:
            continue
        d = distance(center,(e["lat"],e["lon"]))
        if d <= radius and (minimum is None or (e["mag"] is not None and e["mag"] >= minimum)):
            chosen.append(dict(e, distance_km=round(d,2)))
    return sorted(chosen,key=lambda e:e["time_utc"],reverse=True)

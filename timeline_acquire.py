"""Explicit bounded requests; all frames must succeed before publishing timeline."""
from datetime import timedelta,date
from pathlib import Path
import tempfile
from . import weather_live,marine_live
from ._core.noaa import cycle_parse
from .data_validator import validate_store
from .timeline_archive import write_series,MAX_FRAMES,validate_fields
from ._core.grid import iso
NOAA_FIELDS={"wind","u10","v10","temperature","wave","rainfall","clouds","pressure"}
ATMOS_FIELDS={"wind","u10","v10","temperature"}
def leads(value):
    a=[int(x) for x in value.split(",")]
    if not 1<=len(a)<=MAX_FRAMES or a!=sorted(set(a)) or any(x<0 or x>120 for x in a):raise ValueError("Use 1–25 ascending unique leads 0–120")
    return a
def forecast(root,cycle,hours,cadence=6,resolution=1,fetcher=None,atmos_only=False):
    if not 1<=cadence<=168 or not 1<=resolution<=5:raise ValueError("Timeline resolution must be 1–5 degrees; cadence 1–168 h")
    run=cycle_parse(cycle)
    if fetcher is None:fetcher=weather_live.fetch_atmos_cycle if atmos_only else weather_live.fetch_cycle
    expected=ATMOS_FIELDS if atmos_only else NOAA_FIELDS
    if not 1<=len(hours)<=MAX_FRAMES or hours!=sorted(set(hours)) or any(x<0 or x>120 for x in hours) or any((b-a)%cadence for a,b in zip(hours,hours[1:])):raise ValueError("Invalid forecast lead sequence")
    frames=[]
    with tempfile.TemporaryDirectory() as tmp:
        for h in hours:
            fields=fetcher(cycle,tmp,h,resolution)
            if set(fields)!=expected:raise ValueError("Incomplete NOAA frame")
            if validate_fields(fields,"forecast","model")!=(iso(run+timedelta(hours=h)),iso(run)):raise ValueError("NOAA returned unexpected run/lead")
            frames.append(fields)
    return write_series(root,frames,"forecast",cadence)
def history(root,cycles,cadence=6,resolution=1,fetcher=None):
    if not 1<=cadence<=168 or not 1<=resolution<=5:raise ValueError("Invalid cadence or timeline resolution")
    if not 1<=len(cycles)<=MAX_FRAMES or cycles!=sorted(set(cycles)):raise ValueError("Invalid historical cycles")
    dates=[cycle_parse(x) for x in cycles]
    if any((b-a).total_seconds()%(cadence*3600) for a,b in zip(dates,dates[1:])):raise ValueError("Historical cycles off cadence")
    if fetcher is None:fetcher=weather_live.fetch_cycle
    with tempfile.TemporaryDirectory() as tmp:
        frames=[fetcher(c,tmp,0,resolution) for c in cycles]
    if any(set(f)!=NOAA_FIELDS for f in frames):raise ValueError("Incomplete NOAA frame")
    if any(validate_fields(f,"history","model")!=(iso(d),iso(d)) for f,d in zip(frames,dates)):raise ValueError("Unexpected historical run")
    return write_series(root,frames,"history",cadence)
def ocean(root,days,raw_dir,resolution=1,fetcher=None):
    if not 1<=resolution<=5:raise ValueError("Timeline resolution must be 1–5 degrees")
    if not 1<=len(days)<=MAX_FRAMES or days!=sorted(set(days)):raise ValueError("Use 1–25 ascending unique dates")
    for day in days:date.fromisoformat(day)
    if fetcher is None:fetcher=marine_live.acquire
    frames=[]
    with tempfile.TemporaryDirectory() as tmp:
        for i,day in enumerate(days):
            folder=Path(tmp)/str(i)
            fetcher(day,raw_dir,folder,resolution)
            fs=validate_store(folder)
            from .marine_catalog import OCEAN_FIELDS
            if set(fs)!=set(OCEAN_FIELDS) or validate_fields(fs,"ocean_daily","model")[0][:10]!=day:raise ValueError("Incomplete or wrong Marine day")
            frames.append(fs)
    return write_series(root,frames,"ocean_daily",24)
def from_stores(root,stores,mode,cadence,kind="model"):
    return write_series(root,[validate_store(p) for p in stores],mode,cadence,kind)

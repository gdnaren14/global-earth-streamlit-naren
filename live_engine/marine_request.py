"""Bounded daily Copernicus Marine plan (4 dataset IDs, 7 provider variables)."""
from datetime import date,datetime,timedelta,timezone
from .marine_catalog import DATASETS

def day(value):
    if not isinstance(value,str):raise ValueError("Date must use YYYY-MM-DD")
    try:d=date.fromisoformat(value)
    except ValueError:raise ValueError("Invalid UTC calendar date")
    if value!=d.isoformat():raise ValueError("Use canonical YYYY-MM-DD")
    return d.isoformat()

def latest_day(now=None,lag_days=1):
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None or not isinstance(lag_days,int) or not 0<=lag_days<=14:raise ValueError("UTC-aware clock and lag 0–14 days required")
    return (now.astimezone(timezone.utc).date()-timedelta(days=lag_days)).isoformat()

def plan(value):
    d=day(value);out={}
    for group,(dataset,variables) in DATASETS.items():
        kw={"dataset_id":dataset,"variables":list(variables),
            "start_datetime":d+"T00:00:00","end_datetime":d+"T23:59:59",
            "coordinates_selection_method":"inside"}
        if group!="surface":
            kw.update(minimum_depth=0.0,maximum_depth=250.0 if group in ("temperature","salinity") else 2.0)
        out[group]=kw
    return out

def open_group(group,value,opener=None):
    if opener is None:
        import copernicusmarine
        opener=copernicusmarine.open_dataset
    # The toolbox uses its credential file or environment variables; no tokens in request metadata.
    return opener(**plan(value)[group])

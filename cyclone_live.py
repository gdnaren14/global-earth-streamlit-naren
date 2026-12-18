"""NOAA NHC active storms (Atlantic/eastern and central Pacific coverage only)."""
from .api_client import fetch_json,envelope
URL="https://www.nhc.noaa.gov/CurrentStorms.json"
def parse(obj):
    rows=obj["activeStorms"]
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):raise ValueError("Invalid NHC feed")
    return envelope("NOAA NHC active storms (regional, not global)",URL,rows)
def fetch():return parse(fetch_json(URL))

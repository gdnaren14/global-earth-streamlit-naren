"""Point-model API client. No secrets; confirm provider terms before deployment."""
from datetime import datetime, timezone
import math

ENDPOINTS = {
    "weather": ("https://api.open-meteo.com/v1/forecast",
                "temperature_2m,wind_speed_10m,wind_direction_10m,"
                "wind_gusts_10m,surface_pressure,relative_humidity_2m"),
    "marine": ("https://marine-api.open-meteo.com/v1/marine",
               "wave_height,wave_direction,wave_period"),
    "air": ("https://air-quality-api.open-meteo.com/v1/air-quality",
            "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,ozone"),
}

def utc_now():
    return datetime.now(timezone.utc)

def utc_parse(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

def fetch_point(product, lat, lon, get=None):
    if get is None:
        import requests
        get = requests.get
    if product not in ENDPOINTS:
        raise ValueError("Unknown product")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    url, fields = ENDPOINTS[product]
    params = {"latitude": lat, "longitude": lon,
              "hourly": fields, "timezone": "UTC", "forecast_days": 2}
    if product == "weather":
        params["wind_speed_unit"] = "ms"
    response = get(url, params=params, timeout=(8, 25))
    response.raise_for_status()
    obj = response.json()
    if obj.get("error") or "hourly" not in obj:
        raise ValueError("Provider returned no hourly data")
    times = obj["hourly"].get("time", [])
    if not times:
        raise ValueError("Provider supplied empty time axis")
    units = obj.get("hourly_units", {})
    now = utc_now()
    times_utc = [utc_parse(x) for x in times]
    i = min(range(len(times_utc)), key=lambda n: abs(times_utc[n]-now))
    values = {}
    for var in fields.split(","):
        series = obj["hourly"].get(var, [])
        val = series[i] if len(series) == len(times) else None
        if not isinstance(val, (float, int)) or not math.isfinite(val):
            val = None
        values[var] = {"value": val, "unit": units.get(var, "unknown")}
    return {"product": product, "source": "Open-Meteo / upstream model",
            "requested_lat": lat, "requested_lon": lon,
            "grid_lat": obj.get("latitude"), "grid_lon": obj.get("longitude"),
            "valid_time": times_utc[i].isoformat(),
            "fetched_at": now.isoformat(), "values": values}

def wind_components(speed, direction_from_deg):
    rad = math.radians(direction_from_deg)
    return -speed*math.sin(rad), -speed*math.cos(rad)

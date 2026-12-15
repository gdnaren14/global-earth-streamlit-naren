import requests

ENDPOINTS = {
    "weather": (
        "https://api.open-meteo.com/v1/forecast",
        "temperature_2m,relative_humidity_2m,"
        "wind_speed_10m,wind_direction_10m,"
        "surface_pressure,cloud_cover,precipitation"
    ),
    "marine": (
        "https://marine-api.open-meteo.com/v1/marine",
        "wave_height,wave_direction,wave_period"
    ),
    "air_quality": (
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        "pm2_5,pm10,dust,carbon_monoxide,"
        "nitrogen_dioxide,sulphur_dioxide,ozone"
    )
}


def fetch_data(mode, latitude, longitude):

    url, variables = ENDPOINTS[mode]

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": variables,
        "timezone": "GMT",
        "forecast_days": 1
    }

    if mode == "weather":
        params["wind_speed_unit"] = "ms"

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if "hourly" not in data:
        raise ValueError("Missing hourly data")

    return data

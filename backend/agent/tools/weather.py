import httpx
from typing import Optional
from backend.config import OPEN_METEO_URL

#maps wmo weather codes to human readable descriptions
WMO_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    80: "Slight showers", 81: "Moderate showers", 82: "Violent showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


async def get_weather(latitude: float, longitude: float, date: Optional[str] = None) -> dict:
    #fetch 3 days so we can filter to whichever date the agent requests
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m,precipitation_probability,weathercode,windspeed_10m",
        "temperature_unit": "fahrenheit",
        "windspeed_unit": "mph",
        "forecast_days": 3,
        "timezone": "America/New_York",
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(OPEN_METEO_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as e:
            return {"error": f"Weather API error: {str(e)}"}

    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    precip = hourly.get("precipitation_probability", [])
    codes = hourly.get("weathercode", [])
    winds = hourly.get("windspeed_10m", [])

    filter_date = date or times[0][:10] if times else None

    hours = []
    for i, t in enumerate(times):
        if filter_date and not t.startswith(filter_date):
            continue
        hours.append({
            "time": t,
            "temp_f": temps[i] if i < len(temps) else None,
            "precip_prob": precip[i] if i < len(precip) else None,
            "condition": WMO_CODES.get(codes[i], "Unknown") if i < len(codes) else "Unknown",
            "wind_mph": winds[i] if i < len(winds) else None,
        })

    if not hours:
        return {"error": f"No weather data found for date: {filter_date}"}

    #precompute a summary so the agent doesn't have to scan through all the hourly entries
    max_precip = max((h["precip_prob"] or 0) for h in hours)
    avg_temp = sum(h["temp_f"] or 0 for h in hours) / len(hours)
    is_bad_weather = max_precip >= 60 or any(
        h["condition"] in {"Thunderstorm", "Heavy rain", "Violent showers"} for h in hours
    )

    return {
        "date": filter_date,
        "summary": {
            "avg_temp_f": round(avg_temp, 1),
            "max_precip_probability": max_precip,
            "is_bad_weather": is_bad_weather,
            "recommendation": "Outdoor activities not recommended" if is_bad_weather else "Outdoor activities OK",
        },
        "hourly": hours,
    }

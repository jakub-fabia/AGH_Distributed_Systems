import logging
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)

async def fetch_weather(latitude: float, longitude: float) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": latitude,
                    "longitude": longitude,
                    "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max",
                    "timezone": "auto",
                    "forecast_days": 7,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        daily = data["daily"]
        days = []
        for i in range(len(daily["time"])):
            days.append({
                "date": daily["time"][i],
                "temp_max": daily["temperature_2m_max"][i],
                "temp_min": daily["temperature_2m_min"][i],
                "weather_code": daily["weather_code"][i],
                "precipitation_probability": daily.get("precipitation_probability_max", [None] * 7)[i],
            })

        temps_max = [d["temp_max"] for d in days]
        temps_min = [d["temp_min"] for d in days]
        avg_temp = round(sum((mx + mn) / 2 for mx, mn in zip(temps_max, temps_min)) / len(days), 1)
        max_temp = round(max(temps_max), 1)
        min_temp = round(min(temps_min), 1)

        suggestion = _packing_suggestion(avg_temp, days)

        return {
            "daily": days,
            "avg_temp": avg_temp,
            "max_temp": max_temp,
            "min_temp": min_temp,
            "packing_suggestion": suggestion,
        }
    except Exception as e:
        logger.error(f"[{datetime.now().isoformat()}] Weather API error: {e}")
        return {"error": "Service temporarily unavailable"}


def _packing_suggestion(avg_temp: float, days: list[dict]) -> str:
    if avg_temp < 5:
        suggestion = "Heavy winter coat required"
    elif avg_temp < 15:
        suggestion = "Warm layers recommended"
    elif avg_temp < 25:
        suggestion = "Light jacket recommended"
    else:
        suggestion = "Summer clothes, stay hydrated"

    rain_any_day = any(
        (d.get("precipitation_probability") or 0) > 60 for d in days
    )
    if rain_any_day:
        suggestion += ". Bring an umbrella"

    return suggestion

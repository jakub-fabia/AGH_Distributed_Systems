import logging
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


async def geocode_city(city_name: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city_name, "count": 1},
            )
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results")
            if not results:
                return None
            r = results[0]
            return {
                "name": r["name"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "country_code": r["country_code"],
            }
    except Exception as e:
        logger.error(f"[{datetime.now().isoformat()}] Geocoding API error: {e}")
        return None

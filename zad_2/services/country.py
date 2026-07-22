import logging
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


async def fetch_country_info(country_code: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://restcountries.com/v3.1/alpha/{country_code}",
                params={"fields": "name,capital,currencies,languages,flag,population,region,subregion,timezones,car"},
            )
            resp.raise_for_status()
            data = resp.json()

        if isinstance(data, list):
            data = data[0]

        currencies = data.get("currencies", {})
        currency_code = next(iter(currencies), "")
        currency_str = currency_code
        if currency_code and currencies[currency_code].get("symbol"):
            currency_str = f"{currencies[currency_code]['symbol']} ({currency_code})"

        languages = data.get("languages", {})
        language = next(iter(languages.values()), "")

        car = data.get("car", {})
        outlet_side = car.get("side", "")

        return {
            "name": data.get("name", {}).get("common", ""),
            "capital": (data.get("capital") or [""])[0],
            "currency": currency_str,
            "language": language,
            "flag": data.get("flag", ""),
            "population": data.get("population"),
            "region": data.get("region", ""),
            "subregion": data.get("subregion", ""),
            "timezones": data.get("timezones", []),
            "driving_side": outlet_side,
        }
    except Exception as e:
        logger.error(f"[{datetime.now().isoformat()}] Country API error: {e}")
        return {"error": "Service temporarily unavailable"}

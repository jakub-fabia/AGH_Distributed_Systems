import asyncio
import logging
import os
import re
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


async def _resolve_airport_code(client: httpx.AsyncClient, city_name: str, api_key: str) -> str:
    resp = await client.get(
        "https://serpapi.com/search",
        params={
            "engine": "google_flights_autocomplete",
            "q": city_name,
            "api_key": api_key,
        },
    )
    resp.raise_for_status()
    data = resp.json()
    suggestions = data.get("suggestions", [])
    for suggestion in suggestions:
        if suggestion.get("position") == 1:
            return suggestion.get("id", city_name)
    raise ValueError(f"Could not resolve airport code for city: {city_name}")


async def fetch_flights(
    origin_city: str,
    destination_city: str,
    departure_date: str,
) -> list[dict] | dict:
    api_key = os.getenv("SERP_API_KEY", "")
    if not api_key:
        return {"error": "SERP_API_KEY not configured"}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            origin_code, dest_code = await asyncio.gather(
                _resolve_airport_code(client, origin_city, api_key),
                _resolve_airport_code(client, destination_city, api_key),
            )

            resp = await client.get(
                "https://serpapi.com/search",
                params={
                    "engine": "google_flights",
                    "departure_id": origin_code,
                    "arrival_id": dest_code,
                    "type": 2,
                    "outbound_date": departure_date,
                    "api_key": api_key,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        flights = _parse_flights(data)
        flights.sort(key=lambda f: f.get("_price_numeric", float("inf")))
        return flights[:5]
    except Exception as e:
        logger.error(f"[{datetime.now().isoformat()}] Flights API error: {e}")
        return {"error": "Service temporarily unavailable"}


def _parse_flights(data: dict) -> list[dict]:
    results = []
    for category in ("best_flights", "other_flights"):
        for flight_group in data.get(category, []):
            legs = flight_group.get("flights", [])
            if not legs:
                continue
            first_leg = legs[0]
            last_leg = legs[-1]

            airline = first_leg.get("airline", "Unknown")
            dep_time = first_leg.get("departure_airport", {}).get("time", "")
            arr_time = last_leg.get("arrival_airport", {}).get("time", "")

            total_duration = flight_group.get("total_duration", 0)
            duration_str = _format_duration(total_duration)
            price_val = flight_group.get("price")
            price_str = f"${price_val}" if price_val else "N/A"

            stops = len(legs) - 1

            results.append({
                "airline": airline,
                "departure_time": dep_time,
                "arrival_time": arr_time,
                "duration": duration_str,
                "price": price_str,
                "stops": stops,
                "duration_minutes": total_duration or _parse_duration_minutes(duration_str),
                "_price_numeric": price_val or float("inf"),
            })

    for r in results:
        r.pop("_price_numeric", None)

    return results


def _format_duration(minutes: int) -> str:
    if not minutes:
        return "N/A"
    h, m = divmod(minutes, 60)
    return f"{h}h {m}m"


def _parse_duration_minutes(duration_str: str) -> int | None:
    match = re.match(r"(\d+)h\s*(\d+)m", duration_str)
    if match:
        return int(match.group(1)) * 60 + int(match.group(2))
    return None

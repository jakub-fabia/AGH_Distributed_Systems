import asyncio
import logging
import os
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader
from slowapi import Limiter
from slowapi.util import get_remote_address

from models.schemas import TravelRequest, TravelResponse
from services.country import fetch_country_info
from services.flights import fetch_flights
from services.geocoding import geocode_city
from services.risk import fetch_travel_risk
from services.weather import fetch_weather

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/travel", tags=["travel"])
limiter = Limiter(key_func=get_remote_address)

api_key_header = APIKeyHeader(name="X-API-Key")


async def verify_api_key(api_key: str = Security(api_key_header)):
    expected = os.getenv("APP_API_KEY", "")
    if not expected or api_key != expected:
        raise HTTPException(status_code=403, detail="Invalid or missing API key")
    return api_key


@router.post("", response_model=TravelResponse, dependencies=[Depends(verify_api_key)])
@limiter.limit("10/minute")
async def plan_travel(request: Request, body: TravelRequest):
    origin_geo = await geocode_city(body.origin_city)
    if not origin_geo:
        raise HTTPException(
            status_code=422,
            detail=f"Could not resolve city: {body.origin_city}. Please check the spelling.",
        )

    dest_geo = await geocode_city(body.destination_city)
    if not dest_geo:
        raise HTTPException(
            status_code=422,
            detail=f"Could not resolve city: {body.destination_city}. Please check the spelling.",
        )

    departure_str = body.departure_date.isoformat()
    dest_country_code = dest_geo["country_code"]

    weather_result, country_result, travel_risk_result, flights_result = await asyncio.gather(
        fetch_weather(dest_geo["latitude"], dest_geo["longitude"]),
        fetch_country_info(dest_country_code),
        fetch_travel_risk(dest_country_code),
        fetch_flights(body.origin_city, body.destination_city, departure_str),
        return_exceptions=True,
    )

    def safe(result):
        if isinstance(result, Exception):
            logger.error(f"[{datetime.now().isoformat()}] Service error: {result}")
            return {"error": "Service temporarily unavailable"}
        return result

    weather_result = safe(weather_result)
    country_result = safe(country_result)
    travel_risk_result = safe(travel_risk_result)
    flights_result = safe(flights_result)

    all_failed = all(
        isinstance(r, dict) and "error" in r
        for r in [weather_result, country_result, travel_risk_result, flights_result]
    )
    if all_failed:
        raise HTTPException(status_code=503, detail="All external services are currently unavailable")

    return TravelResponse(
        destination_city=body.destination_city,
        country=country_result,
        flights=flights_result,
        weather=weather_result,
        travel_risk=travel_risk_result,
    )


@router.get("/health")
async def health_check():
    import httpx

    services = {
        "geocoding": "https://geocoding-api.open-meteo.com/v1/search?name=test&count=1",
        "weather": "https://api.open-meteo.com/v1/forecast?latitude=0&longitude=0&daily=temperature_2m_max",
        "countries": "https://restcountries.com/v3.1/alpha/us?fields=name",
        "travel_risk": "https://api.traveladvisory.io/v1/advisory?code=US",
    }
    status = {}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, url in services.items():
            try:
                resp = await client.get(url)
                status[name] = "ok" if resp.status_code < 400 else f"error ({resp.status_code})"
            except Exception as e:
                status[name] = f"unreachable: {e}"
    return {"status": "ok", "services": status}

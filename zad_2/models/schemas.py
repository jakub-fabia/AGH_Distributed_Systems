from datetime import date
from typing import Optional

from pydantic import BaseModel, field_validator


class TravelRequest(BaseModel):
    origin_city: str
    destination_city: str
    departure_date: date
    @field_validator("origin_city", "destination_city", mode="before")
    @classmethod
    def strip_and_validate(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("Must be a string")
        v = v.strip()
        if not v:
            raise ValueError("Must not be empty")
        if len(v) > 100:
            raise ValueError("Must be at most 100 characters")
        return v

    @field_validator("departure_date")
    @classmethod
    def departure_not_past(cls, v: date) -> date:
        if v < date.today():
            raise ValueError("Departure date must be today or later")
        return v


class CountryInfo(BaseModel):
    name: str
    capital: str
    currency: str
    language: str
    flag: str
    population: Optional[int] = None
    region: str = ""
    subregion: str = ""
    timezones: list[str] = []
    driving_side: str = ""


class FlightOption(BaseModel):
    airline: str
    departure_time: str
    arrival_time: str
    duration: str
    price: str
    stops: int
    duration_minutes: Optional[int] = None


class WeatherDay(BaseModel):
    date: str
    temp_max: float
    temp_min: float
    weather_code: int
    precipitation_probability: Optional[float] = None


class WeatherInfo(BaseModel):
    daily: list[WeatherDay]
    avg_temp: float
    max_temp: float
    min_temp: float
    packing_suggestion: str


class TravelResponse(BaseModel):
    destination_city: str
    country: Optional[CountryInfo | dict] = None
    flights: Optional[list[FlightOption] | dict] = None
    weather: Optional[WeatherInfo | dict] = None
    travel_risk: Optional[dict] = None

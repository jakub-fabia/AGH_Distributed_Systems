import os
import logging
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)

async def fetch_travel_risk(country_code: str) -> dict:
    api_key = os.getenv("RISK_API_KEY", "")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"https://api.traveladvisory.io/v1/advisory?code={country_code}",
                headers={"Authorization": f"Bearer {api_key}"},
            )
            resp.raise_for_status()
            data = resp.json()

            advisory = data.get("advisory", {})
            country = data.get("country", {})
            trend = data.get("trend", {})
            restrictions = data.get("restrictions", {})
            entry_exit = data.get("entry_exit", {})

            return {
                "country_name": country.get("name"),
                "country_code": country.get("code"),
                "flag": country.get("flag"),
                "level": advisory.get("level"),
                "label": advisory.get("label"),
                "headline": advisory.get("headline"),
                "reasons": advisory.get("reasons", []),
                "summary_points": advisory.get("summary_points", []),
                "state_dept_url": advisory.get("state_dept_url"),
                "updated_at": advisory.get("updated_at"),
                "do_not_travel": data.get("do_not_travel", []),
                "trend_direction": trend.get("direction"),
                "trend_signals": trend.get("signals", []),
                "freedom_status": trend.get("freedom_status"),
                "movement_restrictions": restrictions.get("movement_restrictions"),
                "restriction_details": restrictions.get("details", []),
                "visa_required": entry_exit.get("visa_required"),
                "currency": entry_exit.get("currency"),
                "language": entry_exit.get("language"),
                "notable_restrictions": entry_exit.get("notable_restrictions", []),
            }
    except Exception as e:
        logger.error(f"[{datetime.now().isoformat()}] Travel Risk API error: {e}")
        return {"error": "Service temporarily unavailable"}

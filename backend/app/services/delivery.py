"""Pincode lookup (city/state autofill), serviceability and delivery estimates.

City and state come from India Post's public pincode API and are cached in the
`pincodes` collection. Delivery estimates are rule-based on pincode prefixes
until a courier partner (Shiprocket, Delhivery...) is connected; replace
`estimate()` with the courier's serviceability API at that point.
"""
import logging
from datetime import date, datetime, timedelta

import httpx

from ..config import Settings
from ..india import IST, normalise_state, valid_pincode

log = logging.getLogger("elysian.delivery")

METRO_PREFIXES = ("11", "40", "56", "60", "70", "50", "41", "38")  # Delhi, Mumbai, Bengaluru, Chennai,
                                                                  # Kolkata, Hyderabad, Pune, Ahmedabad
REMOTE_PREFIXES = ("18", "19", "78", "79", "744", "68255")  # J&K/Ladakh, North-East, Andaman, Lakshadweep

ZONES = {
    "local": (1, 2),
    "regional": (2, 3),
    "metro": (3, 4),
    "national": (4, 6),
    "remote": (6, 9),
}


def _zone(pincode: str, origin: str) -> str:
    if pincode.startswith(REMOTE_PREFIXES):
        return "remote"
    if pincode[:3] == origin[:3]:
        return "local"
    if pincode[:2] == origin[:2]:
        return "regional"
    if pincode.startswith(METRO_PREFIXES):
        return "metro"
    return "national"


def add_working_days(start: date, days: int) -> date:
    """Add days, skipping Sundays (no pickups or deliveries)."""
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() != 6:
            days -= 1
    return current


def estimate(pincode: str, settings: Settings, today: date | None = None) -> dict:
    if not valid_pincode(pincode) or pincode.startswith(settings.unserviceable_prefixes or ("\0",)):
        return {"pincode": pincode, "serviceable": False, "cod_available": False}

    today = today or datetime.now(IST).date()
    zone = _zone(pincode, settings.seller_pincode)
    low, high = ZONES[zone]
    return {
        "pincode": pincode,
        "serviceable": True,
        "zone": zone,
        "eta_min_days": settings.dispatch_days + low,
        "eta_max_days": settings.dispatch_days + high,
        "deliver_from": add_working_days(today, settings.dispatch_days + low).isoformat(),
        "deliver_by": add_working_days(today, settings.dispatch_days + high).isoformat(),
        "cod_available": not pincode.startswith(settings.cod_blocked_prefixes or ("\0",)),
    }


async def fetch_post_office(pincode: str, settings: Settings) -> dict | None:
    """Ask India Post for the district and state of a pincode."""
    url = settings.pincode_lookup_url.format(pincode=pincode)
    try:
        async with httpx.AsyncClient(timeout=4) as client:
            response = await client.get(url)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Pincode lookup failed for %s: %s", pincode, exc)
        return None

    record = payload[0] if isinstance(payload, list) and payload else {}
    offices = record.get("PostOffice") or []
    if record.get("Status") != "Success" or not offices:
        return {"found": False}
    office = offices[0]
    return {
        "found": True,
        "city": office.get("District") or office.get("Block"),
        "state": normalise_state(office.get("State")) or office.get("State"),
        "localities": sorted({o["Name"].strip() for o in offices if (o.get("Name") or "").strip()})[:20],
    }


async def lookup_place(db, pincode: str, settings: Settings) -> dict | None:
    cached = await db.pincodes.find_one({"pincode": pincode}, {"_id": 0})
    if cached:
        return cached
    place = await fetch_post_office(pincode, settings)
    if place is None:  # lookup service unreachable: don't cache, let the customer type it in
        return None
    doc = {"pincode": pincode, **place}
    await db.pincodes.update_one({"pincode": pincode}, {"$set": doc}, upsert=True)
    return doc


async def check_pincode(db, pincode: str, settings: Settings) -> dict:
    result = estimate(pincode, settings)
    if not valid_pincode(pincode):
        return {**result, "error": "Enter a valid 6-digit pincode"}
    place = await lookup_place(db, pincode, settings)
    if place and place.get("found") is False:
        return {**result, "serviceable": False, "cod_available": False,
                "error": "We couldn't find this pincode"}
    return {**result, "city": (place or {}).get("city"), "state": (place or {}).get("state"),
            "localities": (place or {}).get("localities", [])}

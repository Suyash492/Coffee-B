"""Mobile-number login: one-time passwords and session tokens.

OTPs are stored hashed, expire after OTP_TTL_SECONDS, allow OTP_MAX_ATTEMPTS
guesses, can be re-sent after OTP_RESEND_SECONDS, and are limited to
OTP_MAX_PER_HOUR per number. A verified number gets a signed session token.
"""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException

from ..config import Settings, settings as app_settings
from ..db import get_db
from .notifications import send_otp


class OtpError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(settings: Settings, phone: str, code: str) -> str:
    return hmac.new(settings.jwt_secret.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def _aware(value: datetime) -> datetime:
    """MongoDB returns naive UTC datetimes; make them comparable with aware ones."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


async def request_otp(db, settings: Settings, phone: str) -> dict:
    now = _now()
    latest = await db.otps.find_one({"phone": phone}, sort=[("created_at", -1)])
    if latest:
        wait = settings.otp_resend_seconds - (now - _aware(latest["created_at"])).total_seconds()
        if wait > 0:
            raise OtpError(f"Please wait {int(wait) + 1} seconds before requesting a new code", 429)
    if await db.otp_requests.count_documents({"phone": phone}) >= settings.otp_max_per_hour:
        raise OtpError("Too many codes requested for this number. Try again in an hour.", 429)

    code = f"{secrets.randbelow(1_000_000):06d}"
    await db.otps.delete_many({"phone": phone})
    await db.otps.insert_one({
        "phone": phone,
        "code_hash": _hash(settings, phone, code),
        "attempts": 0,
        "created_at": now,
        "expires_at": now + timedelta(seconds=settings.otp_ttl_seconds),
    })
    await db.otp_requests.insert_one({"phone": phone, "created_at": now})
    try:
        await send_otp(settings, phone, code)
    except Exception as exc:
        await db.otps.delete_many({"phone": phone})
        raise OtpError("We couldn't send the code right now. Please try again.", 502) from exc

    result = {"sent": True, "resend_after": settings.otp_resend_seconds, "expires_in": settings.otp_ttl_seconds}
    if settings.dev_otp_visible:
        result["dev_otp"] = code  # local development only (SMS_PROVIDER=console)
    return result


async def verify_otp(db, settings: Settings, phone: str, code: str) -> None:
    record = await db.otps.find_one({"phone": phone})
    if not record or _aware(record["expires_at"]) < _now():
        raise OtpError("This code has expired. Request a new one.")
    if record["attempts"] >= settings.otp_max_attempts:
        raise OtpError("Too many wrong attempts. Request a new code.", 429)
    if not hmac.compare_digest(record["code_hash"], _hash(settings, phone, code.strip())):
        await db.otps.update_one({"_id": record["_id"]}, {"$inc": {"attempts": 1}})
        left = settings.otp_max_attempts - record["attempts"] - 1
        raise OtpError(f"That code is incorrect. {left} attempt{'s' if left != 1 else ''} left.")
    await db.otps.delete_many({"phone": phone})


async def get_or_create_customer(db, phone: str) -> dict:
    now = _now().isoformat()
    await db.customers.update_one(
        {"phone": phone},
        {"$setOnInsert": {"id": str(uuid.uuid4()), "phone": phone, "name": "", "email": "", "created_at": now},
         "$set": {"last_login_at": now}},
        upsert=True,
    )
    return await db.customers.find_one({"phone": phone}, {"_id": 0})


def create_token(settings: Settings, customer_id: str) -> str:
    payload = {"sub": customer_id, "iat": _now(), "exp": _now() + timedelta(days=settings.jwt_days)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


async def current_customer(authorization: str | None = Header(default=None), db=Depends(get_db)) -> dict:
    """FastAPI dependency: the logged-in customer, or 401."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Please log in with your mobile number")
    try:
        payload = jwt.decode(authorization[7:], app_settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Your session has expired. Please log in again.")
    customer = await db.customers.find_one({"id": payload.get("sub")}, {"_id": 0})
    if not customer:
        raise HTTPException(401, "Please log in with your mobile number")
    return customer

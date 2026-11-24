"""Runtime settings, read once from environment variables (backend/.env).

All money values are stored and computed in paise (1 rupee = 100 paise) so that
no rounding errors creep in; the env file uses rupees for readability.
"""
import logging
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

log = logging.getLogger("elysian")


def _str(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _rupees(name: str, default: int) -> int:
    """Read a rupee amount from env and return paise."""
    return _int(name, default) * 100


def _list(name: str) -> tuple:
    return tuple(x.strip() for x in os.environ.get(name, "").split(",") if x.strip())


@dataclass(frozen=True)
class Settings:
    mongo_url: str
    db_name: str
    cors_origins: tuple
    cors_origin_regex: str  # e.g. https://elysian-.*\.vercel\.app for Vercel preview deployments

    # Auth
    jwt_secret: str
    jwt_days: int
    admin_api_key: str

    # OTP
    otp_ttl_seconds: int
    otp_resend_seconds: int
    otp_max_attempts: int
    otp_max_per_hour: int

    # Messaging providers: "console" (logs only, for local dev) | "msg91" | "meta"
    sms_provider: str
    whatsapp_provider: str
    msg91_auth_key: str
    whatsapp_token: str
    whatsapp_phone_number_id: str
    whatsapp_language: str

    # Storefront money rules (paise)
    free_shipping_min: int
    shipping_fee: int
    cod_fee: int
    cod_max: int

    # Delivery
    pincode_lookup_url: str
    dispatch_days: int
    unserviceable_prefixes: tuple
    cod_blocked_prefixes: tuple

    # Online payments. PAYMENT_PROVIDER: "" (cash on delivery only) | "cashfree"
    payment_provider: str
    payment_timeout_minutes: int
    payment_offer_limit: int  # paise; the gateway's free-fee allowance, for the sales tracker
    frontend_url: str          # where customers return after paying
    public_api_url: str        # public https address of this API, for payment webhooks
    cashfree_app_id: str
    cashfree_secret_key: str
    cashfree_env: str          # "sandbox" (test) | "production"
    cashfree_api_version: str

    # Seller details printed on GST invoices and policy pages
    seller_name: str
    seller_gstin: str
    seller_address: str
    seller_state: str
    seller_pincode: str
    seller_fssai: str
    seller_email: str
    seller_phone: str
    seller_city: str           # courts of this city have jurisdiction (terms of use)
    grievance_officer: str     # required by the Consumer Protection (E-Commerce) Rules, 2020

    @property
    def dev_otp_visible(self) -> bool:
        """When SMS goes to the console, return the OTP in the API so it can be tested."""
        return self.sms_provider == "console"


def load_settings() -> Settings:
    jwt_secret = _str("JWT_SECRET")
    if not jwt_secret:
        jwt_secret = secrets.token_urlsafe(48)
        log.warning("JWT_SECRET not set: using a random secret, sessions reset on restart.")

    return Settings(
        mongo_url=os.environ["MONGO_URL"],
        db_name=os.environ["DB_NAME"],
        cors_origins=_list("CORS_ORIGINS") or ("*",),
        cors_origin_regex=_str("CORS_ORIGIN_REGEX"),
        jwt_secret=jwt_secret,
        jwt_days=_int("JWT_DAYS", 30),
        admin_api_key=_str("ADMIN_API_KEY"),
        otp_ttl_seconds=_int("OTP_TTL_SECONDS", 300),
        otp_resend_seconds=_int("OTP_RESEND_SECONDS", 30),
        otp_max_attempts=_int("OTP_MAX_ATTEMPTS", 5),
        otp_max_per_hour=_int("OTP_MAX_PER_HOUR", 5),
        sms_provider=_str("SMS_PROVIDER", "console").lower(),
        whatsapp_provider=_str("WHATSAPP_PROVIDER", "console").lower(),
        msg91_auth_key=_str("MSG91_AUTH_KEY"),
        whatsapp_token=_str("WHATSAPP_TOKEN"),
        whatsapp_phone_number_id=_str("WHATSAPP_PHONE_NUMBER_ID"),
        whatsapp_language=_str("WHATSAPP_LANGUAGE", "en"),
        free_shipping_min=_rupees("FREE_SHIPPING_MIN_RUPEES", 999),
        shipping_fee=_rupees("SHIPPING_FEE_RUPEES", 79),
        cod_fee=_rupees("COD_FEE_RUPEES", 49),
        cod_max=_rupees("COD_MAX_RUPEES", 10000),
        pincode_lookup_url=_str("PINCODE_LOOKUP_URL", "https://api.postalpincode.in/pincode/{pincode}"),
        dispatch_days=_int("DISPATCH_DAYS", 1),
        unserviceable_prefixes=_list("UNSERVICEABLE_PINCODE_PREFIXES"),
        cod_blocked_prefixes=_list("COD_BLOCKED_PINCODE_PREFIXES"),
        payment_provider=_str("PAYMENT_PROVIDER").lower(),
        payment_timeout_minutes=_int("PAYMENT_TIMEOUT_MINUTES", 30),
        payment_offer_limit=_rupees("PAYMENT_OFFER_LIMIT_RUPEES", 2000000),
        frontend_url=_str("FRONTEND_URL", "http://localhost:3000").rstrip("/"),
        public_api_url=_str("PUBLIC_API_URL").rstrip("/"),
        cashfree_app_id=_str("CASHFREE_APP_ID"),
        cashfree_secret_key=_str("CASHFREE_SECRET_KEY"),
        cashfree_env=_str("CASHFREE_ENV", "sandbox").lower(),
        cashfree_api_version=_str("CASHFREE_API_VERSION", "2025-01-01"),
        seller_name=_str("SELLER_NAME", "Elysian Roasters"),
        seller_gstin=_str("SELLER_GSTIN"),
        seller_address=_str("SELLER_ADDRESS"),
        seller_state=_str("SELLER_STATE", "Karnataka"),
        seller_pincode=_str("SELLER_PINCODE", "560001"),
        seller_fssai=_str("SELLER_FSSAI"),
        seller_email=_str("SELLER_EMAIL"),
        seller_phone=_str("SELLER_PHONE"),
        seller_city=_str("SELLER_CITY", "Bengaluru"),
        grievance_officer=_str("GRIEVANCE_OFFICER"),
    )


settings = load_settings()

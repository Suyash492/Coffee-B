"""Request bodies accepted by the API, with validation."""
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .india import STATES, normalise_phone, normalise_state, valid_gstin, valid_pincode

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _phone(value: str) -> str:
    phone = normalise_phone(value)
    if not phone:
        raise ValueError("Enter a valid 10-digit Indian mobile number")
    return phone


class CartItemIn(BaseModel):
    product: str = Field(max_length=80)
    options: dict[str, str] = Field(default_factory=dict)          # e.g. {"size": "250g"}
    customisations: dict[str, str] = Field(default_factory=dict)   # e.g. {"grind": "espresso"}
    plan: str | None = None                                        # repeat-delivery plan
    quantity: int = Field(default=1, ge=1, le=20)


class QuoteIn(BaseModel):
    items: list[CartItemIn] = Field(max_length=50)
    state: str | None = None
    payment_method: Literal["cod", "online"] = "cod"


class OtpRequestIn(BaseModel):
    phone: str

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, value: str) -> str:
        return _phone(value)


class OtpVerifyIn(OtpRequestIn):
    code: str = Field(min_length=4, max_length=8)


class ProfileIn(BaseModel):
    name: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=120)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip()
        if value and not _EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address")
        return value


class AddressIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    line1: str = Field(min_length=3, max_length=200)
    line2: str = Field(default="", max_length=200)
    landmark: str = Field(default="", max_length=100)
    pincode: str
    city: str = Field(min_length=2, max_length=80)
    state: str

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, value: str) -> str:
        return _phone(value)

    @field_validator("pincode")
    @classmethod
    def _pincode(cls, value: str) -> str:
        value = value.strip()
        if not valid_pincode(value):
            raise ValueError("Enter a valid 6-digit pincode")
        return value

    @field_validator("state")
    @classmethod
    def _state(cls, value: str) -> str:
        state = normalise_state(value)
        if state not in STATES:
            raise ValueError("Choose a valid state")
        return state


class GstIn(BaseModel):
    gstin: str
    business_name: str = Field(min_length=2, max_length=120)

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, value: str) -> str:
        value = value.strip().upper()
        if not valid_gstin(value):
            raise ValueError("Enter a valid 15-character GSTIN")
        return value


class OrderIn(BaseModel):
    items: list[CartItemIn] = Field(min_length=1, max_length=50)
    address: AddressIn
    gst: GstIn | None = None
    payment_method: Literal["cod", "online"] = "cod"
    notes: str = Field(default="", max_length=300)


class RefundIn(BaseModel):
    amount_rupees: int | None = Field(default=None, ge=1)  # leave out for a full refund
    note: str = Field(default="", max_length=100)


class StatusIn(BaseModel):
    status: str
    note: str = Field(default="", max_length=300)
    courier: str = Field(default="", max_length=60)
    awb: str = Field(default="", max_length=60)
    tracking_url: str = Field(default="", max_length=300)

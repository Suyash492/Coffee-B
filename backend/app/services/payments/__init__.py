"""Payment gateways behind one interface, so the shop can switch provider with a setting.

Every order stores which provider took its payment (`payment.provider`), so status
checks and refunds for old orders still go to the right gateway after a switch.

To add a gateway (e.g. Razorpay): write a class with the methods of PaymentProvider
in a new module and add it to PROVIDERS below. Then set PAYMENT_PROVIDER in .env.
"""
from dataclasses import dataclass, field

from ...config import Settings


class PaymentError(RuntimeError):
    """The gateway refused a request or couldn't be reached."""


@dataclass
class PaymentResult:
    """A provider-neutral view of where an order's payment stands."""
    state: str                      # "paid" | "pending" | "failed"
    amount: int | None = None       # paise actually paid
    reference: str | None = None    # gateway's payment id
    method: str | None = None       # e.g. "upi", "card", "netbanking"
    message: str = ""
    raw: dict = field(default_factory=dict)


class PaymentProvider:
    name = "base"
    mode = "test"

    async def create_checkout(self, order: dict, customer: dict) -> dict:
        """Start a payment for the order. Returns what the browser needs to open checkout."""
        raise NotImplementedError

    async def resume_checkout(self, order: dict) -> dict | None:
        """Checkout details for an unpaid order again, or None if it can no longer be paid."""
        raise NotImplementedError

    async def fetch_status(self, order: dict) -> PaymentResult:
        raise NotImplementedError

    def verify_webhook(self, headers: dict, raw_body: bytes) -> bool:
        raise NotImplementedError

    def parse_webhook(self, payload: dict) -> tuple[str | None, PaymentResult | None]:
        """(order number, result) from a webhook, or (None, None) for events we ignore."""
        raise NotImplementedError

    async def refund(self, order: dict, amount: int, refund_id: str, note: str) -> dict:
        raise NotImplementedError


def _cashfree(settings: Settings) -> PaymentProvider:
    from .cashfree import CashfreeProvider
    return CashfreeProvider(settings)


# name -> factory(settings). Tests register a fake provider here.
PROVIDERS = {"cashfree": _cashfree}


def get_provider(settings: Settings, name: str | None = None) -> PaymentProvider | None:
    """The provider for new payments (default), or a named one for an existing order."""
    name = (name or settings.payment_provider or "").lower()
    factory = PROVIDERS.get(name)
    if not factory:
        return None
    provider = factory(settings)
    return provider if getattr(provider, "configured", True) else None

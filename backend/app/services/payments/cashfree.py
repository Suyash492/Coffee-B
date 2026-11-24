"""Cashfree Payment Gateway (https://www.cashfree.com/docs).

Flow: create a Cashfree order with our order number as its order_id, open Cashfree's
checkout in the browser with the returned payment_session_id, then confirm the result
on our server (Get Order / Get Payments, or the signed webhook). Never trust the
browser redirect alone.

Settings (backend/.env): CASHFREE_APP_ID, CASHFREE_SECRET_KEY,
CASHFREE_ENV=sandbox|production, CASHFREE_API_VERSION.
"""
import base64
import hashlib
import hmac
import logging
from datetime import datetime, timedelta, timezone

import httpx

from ...config import Settings
from ...india import IST
from . import PaymentError, PaymentProvider, PaymentResult

log = logging.getLogger("elysian.cashfree")

BASE_URLS = {"sandbox": "https://sandbox.cashfree.com/pg", "production": "https://api.cashfree.com/pg"}

# Cashfree payment_group values -> short labels for invoices and order pages
METHOD_LABELS = {
    "upi": "UPI", "credit_card": "Credit card", "debit_card": "Debit card", "net_banking": "Netbanking",
    "wallet": "Wallet", "cardless_emi": "Cardless EMI", "credit_card_emi": "Card EMI",
    "debit_card_emi": "Card EMI", "pay_later": "Pay later", "prepaid_card": "Prepaid card",
}


def _rupees(paise: int) -> float:
    return round(paise / 100, 2)


def _paise(amount) -> int | None:
    return None if amount is None else int(round(float(amount) * 100))


class CashfreeProvider(PaymentProvider):
    name = "cashfree"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.mode = "production" if settings.cashfree_env == "production" else "sandbox"
        self.base_url = BASE_URLS[self.mode]
        self.configured = bool(settings.cashfree_app_id and settings.cashfree_secret_key)

    # --- HTTP -----------------------------------------------------------------------

    def _headers(self) -> dict:
        return {
            "x-client-id": self.settings.cashfree_app_id,
            "x-client-secret": self.settings.cashfree_secret_key,
            "x-api-version": self.settings.cashfree_api_version,
            "content-type": "application/json",
            "accept": "application/json",
        }

    async def _request(self, method: str, path: str, json: dict | None = None, ok_404: bool = False):
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.request(method, f"{self.base_url}{path}", headers=self._headers(), json=json)
        except httpx.HTTPError as exc:
            raise PaymentError(f"Cashfree unreachable: {exc}") from exc
        if ok_404 and response.status_code == 404:
            return None
        if response.status_code >= 400:
            try:
                detail = response.json().get("message") or response.text
            except ValueError:
                detail = response.text
            log.warning("Cashfree %s %s -> %s: %s", method, path, response.status_code, detail[:300])
            raise PaymentError(f"Cashfree {response.status_code}: {detail[:200]}")
        return response.json()

    def _checkout(self, payment_session_id: str) -> dict:
        return {"provider": self.name, "mode": self.mode, "payment_session_id": payment_session_id}

    # --- Payments -------------------------------------------------------------------

    async def create_checkout(self, order: dict, customer: dict) -> dict:
        expires = datetime.now(timezone.utc) + timedelta(minutes=self.settings.payment_timeout_minutes)
        meta = {"return_url": f"{self.settings.frontend_url}/order/{order['number']}?payment=return"}
        if self.settings.public_api_url.startswith("https://"):  # Cashfree only calls https webhooks
            meta["notify_url"] = f"{self.settings.public_api_url}/api/payments/webhook/cashfree"
        body = {
            "order_id": order["number"],
            "order_amount": _rupees(order["totals"]["total"]),
            "order_currency": "INR",
            "customer_details": {
                "customer_id": customer["id"].replace("-", ""),  # alphanumeric only
                "customer_phone": customer["phone"],
                **({"customer_name": order["address"]["name"]} if len(order["address"]["name"]) >= 3 else {}),
                **({"customer_email": customer["email"]} if customer.get("email") else {}),
            },
            "order_meta": meta,
            "order_expiry_time": expires.astimezone(IST).isoformat(timespec="seconds"),
            "order_note": f"Elysian Roasters order {order['number']}",
        }
        data = await self._request("POST", "/orders", json=body)
        return {**self._checkout(data["payment_session_id"]), "gateway_order_id": data.get("cf_order_id")}

    async def resume_checkout(self, order: dict) -> dict | None:
        data = await self._request("GET", f"/orders/{order['number']}", ok_404=True)
        if not data or data.get("order_status") != "ACTIVE" or not data.get("payment_session_id"):
            return None
        return self._checkout(data["payment_session_id"])

    async def fetch_status(self, order: dict) -> PaymentResult:
        data = await self._request("GET", f"/orders/{order['number']}", ok_404=True)
        if data is None:
            return PaymentResult("failed", message="Payment was never started")
        status = data.get("order_status")
        if status == "PAID":
            payment = await self._successful_payment(order["number"])
            return PaymentResult(
                "paid",
                amount=_paise(payment.get("payment_amount", data.get("order_amount"))),
                reference=str(payment.get("cf_payment_id") or "") or None,
                method=METHOD_LABELS.get(payment.get("payment_group"), payment.get("payment_group")),
                raw={"order_status": status},
            )
        if status in ("EXPIRED", "TERMINATED", "TERMINATION_REQUESTED"):
            return PaymentResult("failed", message=f"Payment {status.lower().replace('_', ' ')}", raw={"order_status": status})
        return PaymentResult("pending", raw={"order_status": status})

    async def _successful_payment(self, number: str) -> dict:
        payments = await self._request("GET", f"/orders/{number}/payments") or []
        return next((p for p in payments if p.get("payment_status") == "SUCCESS"), {})

    # --- Webhooks -------------------------------------------------------------------

    def verify_webhook(self, headers: dict, raw_body: bytes) -> bool:
        """Signature = base64(HMAC-SHA256(timestamp + raw body, secret key))."""
        signature = headers.get("x-webhook-signature")
        timestamp = headers.get("x-webhook-timestamp")
        if not signature or not timestamp or not self.configured:
            return False
        digest = hmac.new(self.settings.cashfree_secret_key.encode(), timestamp.encode() + raw_body, hashlib.sha256)
        return hmac.compare_digest(base64.b64encode(digest.digest()).decode(), signature)

    def parse_webhook(self, payload: dict) -> tuple[str | None, PaymentResult | None]:
        kind = payload.get("type")
        data = payload.get("data") or {}
        number = (data.get("order") or {}).get("order_id")
        payment = data.get("payment") or {}
        if kind == "PAYMENT_SUCCESS_WEBHOOK" and payment.get("payment_status") == "SUCCESS":
            return number, PaymentResult(
                "paid", amount=_paise(payment.get("payment_amount")), reference=str(payment.get("cf_payment_id") or ""),
                method=METHOD_LABELS.get(payment.get("payment_group"), payment.get("payment_group")),
            )
        if kind in ("PAYMENT_FAILED_WEBHOOK", "PAYMENT_USER_DROPPED_WEBHOOK"):
            # A failed attempt doesn't end the order: the customer can retry until it expires.
            return number, PaymentResult("pending", message=payment.get("payment_message") or "")
        return None, None

    # --- Refunds --------------------------------------------------------------------

    async def refund(self, order: dict, amount: int, refund_id: str, note: str) -> dict:
        body = {"refund_amount": _rupees(amount), "refund_id": refund_id, "refund_note": note[:100] or "Refund"}
        data = await self._request("POST", f"/orders/{order['number']}/refunds", json=body)
        return {"refund_id": refund_id, "gateway_refund_id": data.get("cf_refund_id"),
                "status": data.get("refund_status"), "amount": amount}

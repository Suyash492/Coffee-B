"""Payment gateway webhooks: the gateway tells us directly when a payment succeeds.

Cashfree: set the webhook URL to https://<your-api-domain>/api/payments/webhook/cashfree
(PUBLIC_API_URL in .env makes new orders send it automatically). Webhooks need a
public https address, so they don't reach a laptop; locally the shop confirms
payments by asking the gateway when the customer returns.
"""
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from ..config import settings
from ..db import get_db
from ..services.orders import mark_paid
from ..services.payments import get_provider
from .account import queue_order_placed

log = logging.getLogger("elysian.webhooks")
router = APIRouter(prefix="/payments")


@router.post("/webhook/{provider_name}")
async def webhook(provider_name: str, request: Request, background: BackgroundTasks, db=Depends(get_db)):
    provider = get_provider(settings, provider_name)
    if provider is None:
        raise HTTPException(404, "Unknown payment provider")
    raw = await request.body()  # the signature covers the exact bytes, so don't re-serialise
    if not provider.verify_webhook({k.lower(): v for k, v in request.headers.items()}, raw):
        log.warning("Rejected %s webhook with a bad signature", provider_name)
        raise HTTPException(401, "Invalid signature")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Invalid JSON")

    number, result = provider.parse_webhook(payload)
    if number and result and result.state == "paid":
        order, first = await mark_paid(db, number, result)
        if first:
            queue_order_placed(background, db, order)
    # Failed attempts are ignored: the customer can retry until the payment window closes.
    return {"ok": True}

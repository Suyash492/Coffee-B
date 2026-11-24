"""SMS and WhatsApp messages for OTPs and order updates.

Providers are chosen in backend/.env:
  SMS_PROVIDER=console | msg91        WHATSAPP_PROVIDER=console | meta
"console" only writes the message to the server log, for local development.

Going live needs, per event:
  SMS       a DLT-registered template in MSG91 -> MSG91_TEMPLATE_<EVENT>=<template id>
            (template variables are named after the keys in EVENTS below, e.g. ##otp##)
  WhatsApp  an approved template in Meta Business -> WHATSAPP_TEMPLATE_<EVENT>=<template name>
            (body parameters are sent in the order of the keys in EVENTS below)
Events without a configured template are skipped for that channel.
"""
import logging
import os
from datetime import datetime, timezone

import httpx

from ..config import Settings

log = logging.getLogger("elysian.notify")

# event -> (variables in order, preview text used by the console provider)
EVENTS = {
    "otp": (("otp",), "{otp} is your Elysian Roasters verification code. It expires in 5 minutes."),
    "order_placed": (("name", "order", "amount", "eta"),
                     "Hi {name}, your Elysian order {order} for {amount} is confirmed. Expected by {eta}."),
    "order_shipped": (("name", "order", "courier", "tracking"),
                      "Hi {name}, order {order} has shipped with {courier}. Track: {tracking}"),
    "order_out_for_delivery": (("name", "order"), "Hi {name}, order {order} is out for delivery today."),
    "order_delivered": (("name", "order"), "Hi {name}, order {order} has been delivered. Enjoy your coffee!"),
    "order_cancelled": (("name", "order"), "Hi {name}, order {order} has been cancelled."),
}

WHATSAPP_EVENTS = {"order_placed", "order_shipped", "order_out_for_delivery", "order_delivered", "order_cancelled"}


class NotificationError(RuntimeError):
    pass


def _render(event: str, data: dict) -> str:
    keys, text = EVENTS[event]
    return text.format(**{k: data.get(k, "") for k in keys})


async def _send_sms(settings: Settings, phone: str, event: str, data: dict) -> str:
    if settings.sms_provider == "console":
        log.info("[SMS to %s] %s", phone, _render(event, data))
        return "logged"
    if settings.sms_provider == "msg91":
        template_id = os.environ.get(f"MSG91_TEMPLATE_{event.upper()}")
        if not template_id:
            return "skipped: no template"
        keys = EVENTS[event][0]
        recipient = {"mobiles": f"91{phone}", **{k: str(data.get(k, "")) for k in keys}}
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                "https://control.msg91.com/api/v5/flow",
                headers={"authkey": settings.msg91_auth_key, "content-type": "application/json"},
                json={"template_id": template_id, "short_url": "0", "recipients": [recipient]},
            )
        if response.status_code >= 400:
            raise NotificationError(f"MSG91 {response.status_code}: {response.text[:200]}")
        return "sent"
    raise NotificationError(f"Unknown SMS_PROVIDER '{settings.sms_provider}'")


async def _send_whatsapp(settings: Settings, phone: str, event: str, data: dict) -> str:
    if settings.whatsapp_provider == "console":
        log.info("[WhatsApp to %s] %s", phone, _render(event, data))
        return "logged"
    if settings.whatsapp_provider == "meta":
        template = os.environ.get(f"WHATSAPP_TEMPLATE_{event.upper()}")
        if not template:
            return "skipped: no template"
        keys = EVENTS[event][0]
        body = {
            "messaging_product": "whatsapp",
            "to": f"91{phone}",
            "type": "template",
            "template": {
                "name": template,
                "language": {"code": settings.whatsapp_language},
                "components": [{"type": "body", "parameters": [
                    {"type": "text", "text": str(data.get(k, ""))} for k in keys]}],
            },
        }
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"https://graph.facebook.com/v20.0/{settings.whatsapp_phone_number_id}/messages",
                headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
                json=body,
            )
        if response.status_code >= 400:
            raise NotificationError(f"WhatsApp {response.status_code}: {response.text[:200]}")
        return "sent"
    raise NotificationError(f"Unknown WHATSAPP_PROVIDER '{settings.whatsapp_provider}'")


async def send_otp(settings: Settings, phone: str, code: str) -> None:
    """OTPs go by SMS only, and failures are raised so the customer can retry."""
    await _send_sms(settings, phone, "otp", {"otp": code})


async def notify_order(db, settings: Settings, event: str, phone: str, data: dict, order_number: str) -> None:
    """Send an order update on SMS and WhatsApp. Never raises: a failed message must not
    break an order. Every attempt is recorded in the `notifications` collection."""
    channels = [("sms", _send_sms)]
    if event in WHATSAPP_EVENTS:
        channels.append(("whatsapp", _send_whatsapp))
    for channel, send in channels:
        try:
            status = await send(settings, phone, event, data)
        except Exception as exc:  # noqa: BLE001 - log and carry on
            log.warning("%s %s for %s failed: %s", channel, event, order_number, exc)
            status = f"failed: {exc}"
        await db.notifications.insert_one({
            "order": order_number, "event": event, "channel": channel, "phone": phone,
            "status": status, "created_at": datetime.now(timezone.utc).isoformat(),
        })

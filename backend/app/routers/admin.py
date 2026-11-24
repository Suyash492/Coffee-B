"""Staff endpoints for order handling, protected by the X-Admin-Key header (ADMIN_API_KEY).

A full admin panel is planned; until then these can be called from any HTTP client, e.g.
  curl -X PATCH http://localhost:8001/api/admin/orders/EL261125-AB12/status \
       -H "X-Admin-Key: <key>" -H "Content-Type: application/json" \
       -d '{"status": "shipped", "courier": "Delhivery", "awb": "123", "tracking_url": "https://..."}'

  curl http://localhost:8001/api/admin/payments/summary -H "X-Admin-Key: <key>"
"""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException

from ..config import settings
from ..db import get_db
from ..schemas import RefundIn, StatusIn
from ..services.notifications import notify_order
from ..services.orders import NOTIFY_EVENTS, STATUSES, change_status, online_sales, refund_payment, sync_payment
from .account import invoice_payload, queue_order_placed


def require_admin(x_admin_key: str | None = Header(default=None)) -> None:
    if not settings.admin_api_key:
        raise HTTPException(503, "Admin access is not configured (set ADMIN_API_KEY)")
    if not x_admin_key or not secrets.compare_digest(x_admin_key, settings.admin_api_key):
        raise HTTPException(401, "Invalid admin key")


router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


async def _settle_stale_payments(db, background: BackgroundTasks) -> None:
    """Resolve online orders whose customer never came back from the gateway."""
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    async for order in db.orders.find({"status": "pending_payment", "created_at": {"$lt": cutoff}}, {"_id": 0}):
        order, first = await sync_payment(db, settings, order)
        if first:
            queue_order_placed(background, db, order)


@router.get("/orders")
async def list_orders(background: BackgroundTasks, status: str | None = None, limit: int = 50, db=Depends(get_db)):
    await _settle_stale_payments(db, background)
    query = {"status": status} if status else {}
    cursor = db.orders.find(query, {"_id": 0}).sort("created_at", -1).limit(min(limit, 200))
    return [order async for order in cursor]


@router.patch("/orders/{number}/status")
async def update_status(number: str, payload: StatusIn, background: BackgroundTasks, db=Depends(get_db)):
    if payload.status not in STATUSES:
        raise HTTPException(400, f"Status must be one of: {', '.join(STATUSES)}")
    tracking = None
    if payload.courier or payload.awb or payload.tracking_url:
        tracking = {"courier": payload.courier, "awb": payload.awb, "url": payload.tracking_url}
    order = await change_status(db, settings, number, payload.status, note=payload.note, tracking=tracking)

    event = NOTIFY_EVENTS.get(payload.status)
    if event:
        tracking = order.get("tracking") or {}
        background.add_task(
            notify_order, db, settings, event, order["phone"],
            {"name": order["address"]["name"].split()[0], "order": number,
             "courier": tracking.get("courier") or "our courier partner",
             "tracking": tracking.get("url") or tracking.get("awb") or "-"},
            number,
        )
    return order


@router.post("/orders/{number}/refund")
async def refund(number: str, payload: RefundIn, db=Depends(get_db)):
    """Refund part or all of an online payment without cancelling the order (e.g. a damaged bag)."""
    order = await db.orders.find_one({"number": number}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    amount = payload.amount_rupees * 100 if payload.amount_rupees else None
    return await refund_payment(db, settings, order, amount=amount, note=payload.note)


@router.get("/payments/summary")
async def payments_summary(db=Depends(get_db)):
    """Online sales per gateway, and how much of the free-fee allowance is used."""
    return await online_sales(db, settings)


@router.get("/orders/{number}/invoice")
async def invoice(number: str, db=Depends(get_db)):
    order = await db.orders.find_one({"number": number}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if not order.get("invoice"):
        raise HTTPException(404, "No invoice yet: the order hasn't been paid")
    return invoice_payload(order)

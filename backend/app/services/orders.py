"""Order placement, payments, stock, status changes and GST invoice numbers.

Cash on delivery orders start as "placed". Online orders start as "pending_payment"
and only become "placed" once the gateway confirms the money arrived; they get their
GST invoice number at that moment, so invoice numbers have no gaps.
"""
import logging
import secrets
from datetime import datetime, timedelta, timezone

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..config import Settings
from ..db import next_sequence
from ..india import IST, STATES, normalise_state
from .payments import PaymentError, PaymentResult, get_provider
from .pricing import PricingError, load_catalog, price_cart

log = logging.getLogger("elysian.orders")

STATUSES = {
    "pending_payment": "Awaiting payment",
    "payment_failed": "Payment not completed",
    "placed": "Order placed",
    "confirmed": "Confirmed",
    "shipped": "Shipped",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}

# Changes staff may make. Payment states are only changed by the payment flow.
TRANSITIONS = {
    "pending_payment": {"cancelled"},
    "payment_failed": set(),
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"shipped", "cancelled"},
    "shipped": {"out_for_delivery", "delivered"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}

NOTIFY_EVENTS = {
    "shipped": "order_shipped",
    "out_for_delivery": "order_out_for_delivery",
    "delivered": "order_delivered",
    "cancelled": "order_cancelled",
}


class OrderError(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def financial_year(day: datetime) -> str:
    """Indian financial year label, April to March: '26-27'."""
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


async def _reserve_stock(db, lines: list) -> list:
    """Decrement stock for tracked variants; undo everything if any line is short."""
    reserved = []
    for line in lines:
        if line["stock"] is None:
            continue
        result = await db.products.update_one(
            {"slug": line["product"], "variants": {"$elemMatch": {"sku": line["sku"], "stock": {"$gte": line["quantity"]}}}},
            {"$inc": {"variants.$.stock": -line["quantity"]}},
        )
        if result.modified_count != 1:
            await release_stock(db, reserved)
            raise OrderError(f"Sorry, {line['name']} ({line['option_labels'].get('size', '')}) is out of stock")
        reserved.append(line)
    return reserved


async def release_stock(db, lines: list) -> None:
    for line in lines:
        if not line.get("stock_tracked", line.get("stock") is not None):
            continue
        await db.products.update_one(
            {"slug": line["product"], "variants.sku": line["sku"]},
            {"$inc": {"variants.$.stock": line["quantity"]}},
        )


async def _assign_invoice(db, number: str) -> dict:
    local = _now().astimezone(IST)
    fy = financial_year(local)
    seq = await next_sequence(db, f"invoice-{fy}")
    invoice = {"number": f"EL/{fy}/{seq:05d}", "date": local.date().isoformat()}
    await db.orders.update_one({"number": number}, {"$set": {"invoice": invoice}})
    return invoice


async def place_order(db, settings: Settings, *, customer: dict, items: list, address: dict,
                      gst: dict | None, payment_method: str, delivery: dict, notes: str = "") -> dict:
    provider = None
    if payment_method == "online":
        provider = get_provider(settings)
        if provider is None:
            raise OrderError("Online payment is not available yet. Please choose cash on delivery.")
    elif payment_method != "cod":
        raise OrderError("Choose a payment method")

    if not delivery.get("serviceable"):
        raise OrderError("Sorry, we don't deliver to this pincode yet")
    if payment_method == "cod" and not delivery.get("cod_available"):
        raise OrderError("Cash on delivery isn't available for this pincode. Please pay online.")

    state = normalise_state(address["state"])
    if state not in STATES:
        raise OrderError("Please choose a valid state")
    address = {**address, "state": state, "state_code": STATES[state]}

    products, categories = await load_catalog(db, [item.get("product") for item in items])
    try:
        quote = price_cart(items, products, categories, settings=settings,
                           buyer_state=state, payment_method=payment_method)
    except PricingError as exc:
        raise OrderError(str(exc)) from exc
    if payment_method == "cod" and not quote["cod_available"]:
        raise OrderError(f"Cash on delivery is available for orders up to ₹{settings.cod_max // 100:,}. "
                         "Please pay online.")

    reserved = await _reserve_stock(db, quote["lines"])
    now = _now()
    local = now.astimezone(IST)  # order numbers, invoice dates and the financial year follow Indian time
    for line in quote["lines"]:
        line["stock_tracked"] = line.pop("stock", None) is not None

    total = quote["totals"]["total"]
    if payment_method == "cod":
        status, note = "placed", "Order placed, pay on delivery"
        payment = {"method": "cod", "status": "pending", "amount_due": total}
    else:
        status, note = "pending_payment", "Waiting for online payment"
        payment = {"method": "online", "provider": provider.name, "mode": provider.mode, "status": "pending",
                   "amount_due": total, "expires_at": (now + timedelta(minutes=settings.payment_timeout_minutes)).isoformat()}

    order = {
        "customer_id": customer["id"],
        "phone": customer["phone"],
        "lines": quote["lines"],
        "charges": quote["charges"],
        "totals": quote["totals"],
        "tax_mode": quote["tax_mode"],
        "tax_by_rate": quote["tax_by_rate"],
        "address": address,
        "gst": gst,  # {"gstin", "business_name"} for business invoices, else None
        "payment": payment,
        "delivery": {k: delivery.get(k) for k in ("zone", "eta_min_days", "eta_max_days", "deliver_from", "deliver_by")},
        "tracking": None,
        "notes": notes,
        "status": status,
        "status_history": [{"status": status, "at": now.isoformat(), "note": note}],
        "invoice": None,
        "created_at": now.isoformat(),
    }

    for _ in range(5):
        order["number"] = f"EL{local:%y%m%d}-{secrets.token_hex(2).upper()}"
        try:
            await db.orders.insert_one(order)
            break
        except DuplicateKeyError:
            continue
    else:
        await release_stock(db, reserved)
        raise OrderError("Couldn't create the order, please try again")
    order.pop("_id", None)

    if payment_method == "cod":
        order["invoice"] = await _assign_invoice(db, order["number"])
        return order

    try:
        checkout = await provider.create_checkout(order, customer)
    except PaymentError as exc:
        await mark_payment_failed(db, order["number"], "Couldn't start the payment")
        raise OrderError("We couldn't start the payment. Please try again or choose cash on delivery.") from exc
    await db.orders.update_one({"number": order["number"]},
                               {"$set": {"payment.gateway_order_id": checkout.get("gateway_order_id")}})
    return {**order, "checkout": checkout}


async def mark_paid(db, number: str, result: PaymentResult) -> tuple[dict | None, bool]:
    """Record a confirmed payment. Safe to call repeatedly (redirect + webhook): returns
    (order, True) only the first time, so notifications go out once."""
    order = await db.orders.find_one({"number": number}, {"_id": 0})
    if not order:
        return None, False
    if result.amount is not None and result.amount != order["payment"]["amount_due"]:
        log.error("Order %s: paid %s but %s was due; leaving for manual review",
                  number, result.amount, order["payment"]["amount_due"])
        await db.orders.update_one({"number": number}, {"$set": {"payment.review": {
            "amount_paid": result.amount, "reference": result.reference, "at": _now().isoformat()}}})
        return order, False

    now = _now().isoformat()
    updated = await db.orders.find_one_and_update(
        {"number": number, "status": {"$in": ["pending_payment", "payment_failed"]}},
        {"$set": {"status": "placed", "payment.status": "paid", "payment.paid_at": now,
                  "payment.reference": result.reference, "payment.instrument": result.method},
         "$push": {"status_history": {"status": "placed", "at": now,
                                      "note": f"Paid online{f' by {result.method}' if result.method else ''}"}}},
        projection={"_id": 0}, return_document=ReturnDocument.AFTER,
    )
    if not updated:
        return order, False  # already recorded
    if order["status"] == "payment_failed":  # paid after we gave up on it: take the stock again
        try:
            await _reserve_stock(db, [{**line, "stock": 0 if line.get("stock_tracked") else None} for line in order["lines"]])
        except OrderError:
            log.warning("Order %s paid late but stock ran out; handle manually", number)
    updated["invoice"] = await _assign_invoice(db, number)
    return updated, True


async def mark_payment_failed(db, number: str, note: str) -> dict | None:
    order = await db.orders.find_one_and_update(
        {"number": number, "status": "pending_payment"},
        {"$set": {"status": "payment_failed", "payment.status": "failed"},
         "$push": {"status_history": {"status": "payment_failed", "at": _now().isoformat(), "note": note}}},
        projection={"_id": 0}, return_document=ReturnDocument.AFTER,
    )
    if order:
        await release_stock(db, order["lines"])
    return order


async def sync_payment(db, settings: Settings, order: dict) -> tuple[dict, bool]:
    """Ask the order's gateway where its payment stands and record the answer."""
    if order["status"] != "pending_payment":
        return order, False
    provider = get_provider(settings, order["payment"].get("provider"))
    if provider is None:
        return order, False
    try:
        result = await provider.fetch_status(order)
    except PaymentError:
        return order, False
    if result.state == "paid":
        updated, first = await mark_paid(db, order["number"], result)
        return updated or order, first
    expired = datetime.fromisoformat(order["payment"]["expires_at"]) + timedelta(minutes=5) < _now()
    if result.state == "failed" or expired:
        return await mark_payment_failed(db, order["number"], result.message or "Payment time ran out") or order, False
    return order, False


async def refund_payment(db, settings: Settings, order: dict, amount: int | None = None, note: str = "") -> dict:
    """Refund an online payment through the gateway that took it (full amount by default)."""
    payment = order["payment"]
    if payment.get("method") != "online" or payment.get("status") not in ("paid", "partly_refunded"):
        raise OrderError("Only paid online orders can be refunded through the gateway")
    already = sum(r["amount"] for r in payment.get("refunds", []))
    amount = amount if amount is not None else payment["amount_due"] - already
    if amount <= 0 or already + amount > payment["amount_due"]:
        raise OrderError("Refund amount is more than what's left to refund")
    provider = get_provider(settings, payment.get("provider"))
    if provider is None:
        raise OrderError(f"The {payment.get('provider')} gateway isn't configured, so it can't refund this order")

    refund_id = f"RF{order['number'].replace('-', '')}{len(payment.get('refunds', [])) + 1}"
    try:
        refund = await provider.refund(order, amount, refund_id, note or f"Refund for order {order['number']}")
    except PaymentError as exc:
        raise OrderError(f"The refund didn't go through: {exc}") from exc
    refund["at"] = _now().isoformat()
    status = "refunded" if already + amount >= payment["amount_due"] else "partly_refunded"
    await db.orders.update_one({"number": order["number"]},
                               {"$push": {"payment.refunds": refund}, "$set": {"payment.status": status}})
    return await db.orders.find_one({"number": order["number"]}, {"_id": 0})


async def change_status(db, settings: Settings, number: str, new_status: str, *, note: str = "",
                        tracking: dict | None = None) -> dict:
    order = await db.orders.find_one({"number": number}, {"_id": 0})
    if not order:
        raise OrderError("Order not found")
    if new_status not in TRANSITIONS.get(order["status"], set()):
        raise OrderError(f"Can't change an order from '{order['status']}' to '{new_status}'")

    # Cancelling a paid online order refunds it first; if the refund fails, nothing changes.
    if new_status == "cancelled" and order["payment"].get("method") == "online" \
            and order["payment"].get("status") == "paid":
        order = await refund_payment(db, settings, order, note="Order cancelled")

    update = {"status": new_status}
    if tracking:
        update["tracking"] = tracking
    if new_status == "delivered" and order["payment"].get("method") == "cod":
        update["payment.status"] = "paid"
    entry = {"status": new_status, "at": _now().isoformat(), "note": note}
    await db.orders.update_one({"number": number}, {"$set": update, "$push": {"status_history": entry}})
    if new_status == "cancelled":
        await release_stock(db, order["lines"])
    return await db.orders.find_one({"number": number}, {"_id": 0})


async def online_sales(db, settings: Settings) -> dict:
    """Online sales per gateway, against the current gateway's free-fee allowance."""
    pipeline = [
        {"$match": {"payment.method": "online", "payment.status": {"$in": ["paid", "partly_refunded", "refunded"]}}},
        {"$group": {"_id": "$payment.provider", "orders": {"$sum": 1}, "amount": {"$sum": "$payment.amount_due"}}},
    ]
    by_provider = {row["_id"]: {"orders": row["orders"], "amount": row["amount"]}
                   async for row in db.orders.aggregate(pipeline)}
    current = by_provider.get(settings.payment_provider, {"orders": 0, "amount": 0})
    return {
        "current_provider": settings.payment_provider or None,
        "by_provider": by_provider,
        "offer_limit": settings.payment_offer_limit,
        "offer_used_pct": round(100 * current["amount"] / settings.payment_offer_limit, 1) if settings.payment_offer_limit else None,
        "offer_remaining": max(0, settings.payment_offer_limit - current["amount"]),
    }

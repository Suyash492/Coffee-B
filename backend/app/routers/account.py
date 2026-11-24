"""Mobile OTP login, profile, and the customer's own orders, payments and invoices."""
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from ..config import settings
from ..db import get_db
from ..india import STATES
from ..schemas import OrderIn, OtpRequestIn, OtpVerifyIn, ProfileIn
from ..services.auth import create_token, current_customer, get_or_create_customer, request_otp, verify_otp
from ..services.delivery import check_pincode
from ..services.notifications import notify_order
from ..services.orders import STATUSES, mark_payment_failed, place_order, sync_payment
from ..services.payments import PaymentError, get_provider

router = APIRouter()


@router.post("/auth/otp")
async def send_code(payload: OtpRequestIn, db=Depends(get_db)):
    return await request_otp(db, settings, payload.phone)


@router.post("/auth/verify")
async def verify_code(payload: OtpVerifyIn, db=Depends(get_db)):
    await verify_otp(db, settings, payload.phone, payload.code)
    customer = await get_or_create_customer(db, payload.phone)
    return {"token": create_token(settings, customer["id"]), "customer": customer}


@router.get("/auth/me")
async def me(customer=Depends(current_customer)):
    return customer


@router.patch("/auth/me")
async def update_me(payload: ProfileIn, customer=Depends(current_customer), db=Depends(get_db)):
    await db.customers.update_one({"id": customer["id"]}, {"$set": payload.model_dump()})
    return {**customer, **payload.model_dump()}


def _friendly_date(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%a, %d %b").replace(" 0", " ") if iso else "soon"


def _format_rupees(paise: int) -> str:
    return f"₹{paise / 100:,.2f}".replace(".00", "")


def order_placed_message(order: dict) -> dict:
    paid = order["payment"]["method"] == "online"
    return {
        "name": order["address"]["name"].split()[0],
        "order": order["number"],
        "amount": f"{_format_rupees(order['totals']['total'])} ({'paid' if paid else 'pay on delivery'})",
        "eta": _friendly_date(order["delivery"]["deliver_by"]),
    }


def queue_order_placed(background: BackgroundTasks, db, order: dict) -> None:
    background.add_task(notify_order, db, settings, "order_placed", order["phone"],
                        order_placed_message(order), order["number"])


@router.post("/orders", status_code=201)
async def create_order(payload: OrderIn, background: BackgroundTasks,
                       customer=Depends(current_customer), db=Depends(get_db)):
    address = payload.address.model_dump()
    delivery = await check_pincode(db, address["pincode"], settings)
    order = await place_order(
        db, settings, customer=customer, items=[i.model_dump() for i in payload.items], address=address,
        gst=payload.gst.model_dump() if payload.gst else None, payment_method=payload.payment_method,
        delivery=delivery, notes=payload.notes,
    )
    if not customer.get("name"):
        await db.customers.update_one({"id": customer["id"]}, {"$set": {"name": address["name"]}})
    if order["status"] == "placed":  # cash on delivery; online orders notify once paid
        queue_order_placed(background, db, order)
    return order


@router.get("/orders")
async def my_orders(customer=Depends(current_customer), db=Depends(get_db)):
    cursor = db.orders.find({"customer_id": customer["id"]}, {"_id": 0}).sort("created_at", -1).limit(100)
    return [order async for order in cursor]


async def _own_order(db, number: str, customer: dict) -> dict:
    order = await db.orders.find_one({"number": number, "customer_id": customer["id"]}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    return order


def _with_label(order: dict) -> dict:
    return {**order, "status_label": STATUSES[order["status"]]}


@router.get("/orders/{number}")
async def my_order(number: str, background: BackgroundTasks, customer=Depends(current_customer), db=Depends(get_db)):
    order = await _own_order(db, number, customer)
    if order["status"] == "pending_payment":
        order, first = await sync_payment(db, settings, order)
        if first:
            queue_order_placed(background, db, order)
    return _with_label(order)


@router.post("/orders/{number}/payment/verify")
async def verify_payment(number: str, background: BackgroundTasks,
                         customer=Depends(current_customer), db=Depends(get_db)):
    """Called when the customer comes back from the gateway: ask the gateway, not the browser."""
    order = await _own_order(db, number, customer)
    order, first = await sync_payment(db, settings, order)
    if first:
        queue_order_placed(background, db, order)
    return _with_label(order)


@router.post("/orders/{number}/payment/retry")
async def retry_payment(number: str, customer=Depends(current_customer), db=Depends(get_db)):
    """Re-open checkout for an order whose payment didn't complete, while it's still payable."""
    order = await _own_order(db, number, customer)
    if order["status"] != "pending_payment":
        raise HTTPException(400, "This order can't be paid any more")
    provider = get_provider(settings, order["payment"].get("provider"))
    if provider is None:
        raise HTTPException(400, "Online payment isn't available right now")
    try:
        checkout = await provider.resume_checkout(order)
    except PaymentError:
        raise HTTPException(502, "Couldn't reach the payment gateway. Please try again.")
    if checkout is None:
        await mark_payment_failed(db, number, "Payment window closed")
        raise HTTPException(400, "The payment window for this order has closed. Please place the order again.")
    return {"checkout": checkout}


def invoice_payload(order: dict) -> dict:
    state = order["address"]["state"]
    return {
        "order": order,
        "seller": {
            "name": settings.seller_name, "gstin": settings.seller_gstin, "address": settings.seller_address,
            "state": settings.seller_state, "state_code": STATES.get(settings.seller_state),
            "fssai": settings.seller_fssai, "email": settings.seller_email, "phone": settings.seller_phone,
        },
        "place_of_supply": f"{STATES.get(state, '')}-{state}",
        "configured": bool(settings.seller_gstin and settings.seller_address),
    }


@router.get("/orders/{number}/invoice")
async def my_invoice(number: str, customer=Depends(current_customer), db=Depends(get_db)):
    order = await _own_order(db, number, customer)
    if not order.get("invoice"):
        raise HTTPException(404, "The invoice is issued once the payment is complete")
    return invoice_payload(order)

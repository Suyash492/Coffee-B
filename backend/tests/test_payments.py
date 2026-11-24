import base64
import hashlib
import hmac
import json
from dataclasses import replace

import httpx
import pytest

from app.config import settings
from app.services.payments import cashfree
from conftest import FakeProvider, login

ADDRESS = {
    "name": "Ravi Kumar", "phone": "9811111111", "line1": "22 MG Road",
    "pincode": "400001", "city": "Mumbai", "state": "Maharashtra",
}
ITEM = {"product": "solace", "options": {"size": "250g"}, "customisations": {"grind": "espresso"}, "quantity": 1}
ADMIN = {"X-Admin-Key": "test-admin-key"}


def place_online(client, headers):
    response = client.post("/api/orders", headers=headers,
                           json={"items": [ITEM], "address": ADDRESS, "payment_method": "online"})
    assert response.status_code == 201, response.text
    return response.json()


# --- Online order flow (fake gateway) ------------------------------------------------

def test_storefront_reports_online_payments(client):
    data = client.get("/api/storefront").json()
    assert data["online_payment_available"] and data["payment_provider"] == "fake"


def test_online_quote_has_no_cod_fee(client):
    quote = client.post("/api/cart/quote", json={"items": [ITEM], "payment_method": "online"}).json()
    assert quote["totals"]["cod_fee"] == 0
    assert quote["totals"]["total"] == 849_00 + settings.shipping_fee  # under the free-delivery threshold


def test_online_order_waits_for_payment_then_gets_invoice(client):
    headers = login(client, "9811111111")
    order = place_online(client, headers)
    assert order["status"] == "pending_payment" and order["invoice"] is None
    assert order["checkout"]["payment_session_id"] == f"session_{order['number']}"
    assert client.get(f"/api/orders/{order['number']}/invoice", headers=headers).status_code == 404

    # Customer returns before the gateway has a result: still pending
    still = client.post(f"/api/orders/{order['number']}/payment/verify", headers=headers).json()
    assert still["status"] == "pending_payment"
    assert client.post(f"/api/orders/{order['number']}/payment/retry", headers=headers).status_code == 200

    FakeProvider.outcomes[order["number"]] = "paid"
    paid = client.post(f"/api/orders/{order['number']}/payment/verify", headers=headers).json()
    assert paid["status"] == "placed" and paid["payment"]["status"] == "paid"
    assert paid["payment"]["instrument"] == "UPI" and paid["invoice"]["number"].startswith("EL/")

    # Verifying again changes nothing (no second invoice, no second message)
    again = client.post(f"/api/orders/{order['number']}/payment/verify", headers=headers).json()
    assert again["invoice"] == paid["invoice"]
    assert client.get(f"/api/orders/{order['number']}/invoice", headers=headers).status_code == 200


def test_failed_payment_closes_order(client):
    headers = login(client, "9811111112")
    order = place_online(client, headers)
    FakeProvider.outcomes[order["number"]] = "failed"
    failed = client.post(f"/api/orders/{order['number']}/payment/verify", headers=headers).json()
    assert failed["status"] == "payment_failed"
    assert client.post(f"/api/orders/{order['number']}/payment/retry", headers=headers).status_code == 400


def test_webhook_confirms_payment_once_and_checks_signature(client):
    headers = login(client, "9811111113")
    order = place_online(client, headers)
    body = {"order": order["number"], "amount": order["payment"]["amount_due"]}
    assert client.post("/api/payments/webhook/fake", json=body).status_code == 401
    assert client.post("/api/payments/webhook/fake", json=body, headers={"x-test-signature": "ok"}).status_code == 200
    placed = client.get(f"/api/orders/{order['number']}", headers=headers).json()
    assert placed["status"] == "placed" and placed["payment"]["reference"] == "pay_wh"
    # A repeated delivery of the same webhook is harmless
    assert client.post("/api/payments/webhook/fake", json=body, headers={"x-test-signature": "ok"}).status_code == 200


def test_wrong_amount_is_not_marked_paid(client):
    headers = login(client, "9811111114")
    order = place_online(client, headers)
    body = {"order": order["number"], "amount": 1_00}
    client.post("/api/payments/webhook/fake", json=body, headers={"x-test-signature": "ok"})
    after = client.get(f"/api/admin/orders?status=pending_payment", headers=ADMIN).json()
    flagged = next(o for o in after if o["number"] == order["number"])
    assert flagged["status"] == "pending_payment" and flagged["payment"]["review"]["amount_paid"] == 1_00


def test_cancelling_paid_online_order_refunds_it(client):
    headers = login(client, "9811111115")
    order = place_online(client, headers)
    FakeProvider.outcomes[order["number"]] = "paid"
    client.post(f"/api/orders/{order['number']}/payment/verify", headers=headers)
    cancelled = client.patch(f"/api/admin/orders/{order['number']}/status", headers=ADMIN,
                             json={"status": "cancelled"}).json()
    assert cancelled["status"] == "cancelled" and cancelled["payment"]["status"] == "refunded"
    assert (order["number"], order["payment"]["amount_due"]) in FakeProvider.refunds


def test_partial_refund_and_sales_summary(client):
    headers = login(client, "9811111116")
    order = place_online(client, headers)
    FakeProvider.outcomes[order["number"]] = "paid"
    client.post(f"/api/orders/{order['number']}/payment/verify", headers=headers)
    part = client.post(f"/api/admin/orders/{order['number']}/refund", headers=ADMIN,
                       json={"amount_rupees": 100, "note": "Damaged bag"}).json()
    assert part["payment"]["status"] == "partly_refunded"
    too_much = client.post(f"/api/admin/orders/{order['number']}/refund", headers=ADMIN,
                           json={"amount_rupees": 100000})
    assert too_much.status_code == 400
    summary = client.get("/api/admin/payments/summary", headers=ADMIN).json()
    assert summary["current_provider"] == "fake" and summary["by_provider"]["fake"]["orders"] >= 1
    assert summary["offer_remaining"] < summary["offer_limit"]


# --- Cashfree connector against its documented API ------------------------------------

@pytest.fixture
def cf(monkeypatch):
    """A Cashfree provider whose HTTP calls go to a recorder instead of the internet."""
    calls = []
    responses = {}

    def handler(request: httpx.Request):
        calls.append(request)
        key = (request.method, request.url.path)
        status, body = responses.get(key, (200, {}))
        return httpx.Response(status, json=body)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(cashfree.httpx, "AsyncClient",
                        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    test_settings = replace(settings, cashfree_app_id="TEST_APP", cashfree_secret_key="TEST_SECRET",
                            cashfree_env="sandbox", public_api_url="https://api.example.in")
    return cashfree.CashfreeProvider(test_settings), calls, responses


ORDER = {
    "number": "EL261125-AB12", "totals": {"total": 1528_20}, "payment": {"amount_due": 1528_20},
    "address": {"name": "Priya Sharma"},
}
CUSTOMER = {"id": "1b2c3d4e-0000-4000-8000-123456789abc", "phone": "9876543210", "email": ""}


@pytest.mark.anyio
async def test_cashfree_create_order_request(cf):
    provider, calls, responses = cf
    responses[("POST", "/pg/orders")] = (200, {"payment_session_id": "session_abc", "cf_order_id": "9001"})
    checkout = await provider.create_checkout(ORDER, CUSTOMER)
    assert checkout == {"provider": "cashfree", "mode": "sandbox", "payment_session_id": "session_abc",
                        "gateway_order_id": "9001"}
    request = calls[0]
    assert str(request.url) == "https://sandbox.cashfree.com/pg/orders"
    assert request.headers["x-client-id"] == "TEST_APP" and request.headers["x-client-secret"] == "TEST_SECRET"
    assert request.headers["x-api-version"]
    body = json.loads(request.content)
    assert body["order_id"] == "EL261125-AB12" and body["order_amount"] == 1528.2
    assert body["customer_details"]["customer_id"].isalnum()          # Cashfree allows alphanumeric only
    assert body["customer_details"]["customer_phone"] == "9876543210"
    assert body["order_meta"]["return_url"].endswith("/order/EL261125-AB12?payment=return")
    assert body["order_meta"]["notify_url"] == "https://api.example.in/api/payments/webhook/cashfree"


@pytest.mark.anyio
async def test_cashfree_status_paid_and_expired(cf):
    provider, _, responses = cf
    responses[("GET", "/pg/orders/EL261125-AB12")] = (200, {"order_status": "PAID", "order_amount": 1528.2})
    responses[("GET", "/pg/orders/EL261125-AB12/payments")] = (200, [
        {"payment_status": "FAILED", "cf_payment_id": 1},
        {"payment_status": "SUCCESS", "cf_payment_id": 2, "payment_amount": 1528.2, "payment_group": "upi"},
    ])
    result = await provider.fetch_status(ORDER)
    assert (result.state, result.amount, result.reference, result.method) == ("paid", 1528_20, "2", "UPI")

    responses[("GET", "/pg/orders/EL261125-AB12")] = (200, {"order_status": "EXPIRED"})
    assert (await provider.fetch_status(ORDER)).state == "failed"
    responses[("GET", "/pg/orders/EL261125-AB12")] = (200, {"order_status": "ACTIVE"})
    assert (await provider.fetch_status(ORDER)).state == "pending"


@pytest.mark.anyio
async def test_cashfree_refund_request(cf):
    provider, calls, responses = cf
    responses[("POST", "/pg/orders/EL261125-AB12/refunds")] = (200, {"cf_refund_id": "77", "refund_status": "PENDING"})
    refund = await provider.refund(ORDER, 500_00, "RFEL261125AB121", "Order cancelled")
    body = json.loads(calls[0].content)
    assert body == {"refund_amount": 500.0, "refund_id": "RFEL261125AB121", "refund_note": "Order cancelled"}
    assert refund["status"] == "PENDING"


def test_cashfree_webhook_signature_and_parsing(cf):
    provider, _, _ = cf
    raw = json.dumps({"type": "PAYMENT_SUCCESS_WEBHOOK", "data": {
        "order": {"order_id": "EL261125-AB12"},
        "payment": {"payment_status": "SUCCESS", "cf_payment_id": 5, "payment_amount": 1528.20,
                    "payment_group": "credit_card"}}}).encode()
    timestamp = "1764000000000"
    signature = base64.b64encode(hmac.new(b"TEST_SECRET", timestamp.encode() + raw, hashlib.sha256).digest()).decode()
    assert provider.verify_webhook({"x-webhook-signature": signature, "x-webhook-timestamp": timestamp}, raw)
    assert not provider.verify_webhook({"x-webhook-signature": signature, "x-webhook-timestamp": "1"}, raw)
    assert not provider.verify_webhook({"x-webhook-signature": signature, "x-webhook-timestamp": timestamp}, raw + b" ")

    number, result = provider.parse_webhook(json.loads(raw))
    assert number == "EL261125-AB12" and result.state == "paid" and result.amount == 1528_20
    assert result.method == "Credit card"
    _, dropped = provider.parse_webhook({"type": "PAYMENT_USER_DROPPED_WEBHOOK", "data": {"order": {"order_id": "X"}}})
    assert dropped.state == "pending"


@pytest.fixture
def anyio_backend():
    return "asyncio"

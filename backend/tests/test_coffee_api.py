from datetime import date

from app.config import settings
from app.india import normalise_phone, valid_gstin
from app.services.delivery import estimate
from app.services.pricing import split_inclusive
from conftest import login

ADDRESS = {
    "name": "Asha Rao", "phone": "9876543210", "line1": "12, 4th Cross, Indiranagar",
    "pincode": "560001", "city": "Bengaluru", "state": "Karnataka",
}
UMBRA_250 = {"product": "umbra", "options": {"size": "250g"}, "customisations": {"grind": "south_indian_filter"},
             "quantity": 2}


# --- Pure helpers ---------------------------------------------------------------------

def test_split_inclusive_gst():
    assert split_inclusive(105_00, 5) == (100_00, 5_00)
    taxable, tax = split_inclusive(749_00, 5)
    assert taxable + tax == 749_00 and taxable == 71333


def test_phone_and_gstin_validation():
    assert normalise_phone("+91 98765 43210") == "9876543210"
    assert normalise_phone("09876543210") == "9876543210"
    assert normalise_phone("1234567890") is None
    assert valid_gstin("27AAPFU0939F1ZV")
    assert not valid_gstin("27AAPFU0939F1ZX")  # wrong checksum


def test_delivery_estimate_zones_skip_sundays():
    monday = date(2026, 11, 23)
    local = estimate("560034", settings, today=monday)
    assert local["zone"] == "local" and local["eta_min_days"] == settings.dispatch_days + 1
    assert estimate("799001", settings, today=monday)["zone"] == "remote"
    assert estimate("400001", settings, today=monday)["zone"] == "metro"
    assert not estimate("012345", settings)["serviceable"]
    # Saturday + 3 working days (1 dispatch + up to 2 local) skips Sunday -> Wednesday
    saturday = date(2026, 11, 28)
    expected = "2026-12-02" if settings.dispatch_days == 1 else None
    if expected:
        assert estimate("560034", settings, today=saturday)["deliver_by"] == expected


# --- Catalog ------------------------------------------------------------------------

def test_catalog_lists_coffee_with_inr_variants(client):
    data = client.get("/api/products?category=coffee").json()
    assert data["total"] == 3
    umbra = next(p for p in data["items"] if p["slug"] == "umbra")
    assert {v["options"]["size"] for v in umbra["variants"]} == {"250g", "500g", "1kg"}
    assert all(v["price"] < v["mrp"] for v in umbra["variants"])
    # Inactive categories (tea, equipment) are hidden until switched on
    assert [c["slug"] for c in client.get("/api/categories").json()] == ["coffee"]


def test_product_detail_includes_category_schema(client):
    product = client.get("/api/products/umbra").json()
    grind = product["category_info"]["customisations"][0]
    assert "south_indian_filter" in [g["value"] for g in grind["values"]]
    assert client.get("/api/products/nope").status_code == 404


# --- Pricing ------------------------------------------------------------------------

def test_quote_one_time_purchase_is_full_price(client):
    quote = client.post("/api/cart/quote", json={"items": [UMBRA_250], "state": "Karnataka"}).json()
    totals = quote["totals"]
    assert totals["subtotal"] == 2 * 749_00          # no hidden subscription discount
    assert totals["shipping"] == 0                    # above free-shipping threshold
    assert totals["cod_fee"] == settings.cod_fee
    assert totals["total"] == 2 * 749_00 + settings.cod_fee
    assert quote["tax_mode"] == "intra" and totals["cgst"] > 0 and totals["igst"] == 0
    assert totals["taxable"] + totals["tax"] == totals["total"]


def test_quote_other_state_uses_igst_and_small_orders_pay_delivery(client):
    item = {**UMBRA_250, "quantity": 1, "product": "afterglow"}
    quote = client.post("/api/cart/quote", json={"items": [item], "state": "Maharashtra"}).json()
    assert quote["tax_mode"] == "inter" and quote["totals"]["cgst"] == 0 and quote["totals"]["igst"] > 0
    assert quote["totals"]["shipping"] == settings.shipping_fee


def test_quote_subscription_plan_discount(client):
    item = {**UMBRA_250, "quantity": 1, "plan": "monthly"}
    line = client.post("/api/cart/quote", json={"items": [item]}).json()["lines"][0]
    assert line["unit_price"] == 674_00  # ₹749 less 10%, rounded to whole rupees


def test_quote_rejects_bad_options(client):
    bad_size = {**UMBRA_250, "options": {"size": "2kg"}}
    assert client.post("/api/cart/quote", json={"items": [bad_size]}).status_code == 400
    bad_grind = {**UMBRA_250, "customisations": {"grind": "turkish"}}
    assert client.post("/api/cart/quote", json={"items": [bad_grind]}).status_code == 400
    unknown = {**UMBRA_250, "product": "not-a-coffee"}
    assert client.post("/api/cart/quote", json={"items": [unknown]}).status_code == 400


# --- Pincode ------------------------------------------------------------------------

def test_pincode_autofill_and_serviceability(client):
    info = client.get("/api/pincode/400001").json()
    assert info["serviceable"] and info["city"] == "Mumbai" and info["state"] == "Maharashtra"
    assert not client.get("/api/pincode/111111").json()["serviceable"]
    assert client.get("/api/pincode/12ab").json()["error"]


# --- OTP login ----------------------------------------------------------------------

def test_otp_login_flow(client):
    assert client.post("/api/auth/otp", json={"phone": "12345"}).status_code == 422
    sent = client.post("/api/auth/otp", json={"phone": "9123456780"}).json()
    wrong = client.post("/api/auth/verify", json={"phone": "9123456780", "code": "000000"
                        if sent["dev_otp"] != "000000" else "111111"})
    assert wrong.status_code == 400 and "attempt" in wrong.json()["detail"]
    ok = client.post("/api/auth/verify", json={"phone": "9123456780", "code": sent["dev_otp"]})
    assert ok.status_code == 200
    headers = {"Authorization": f"Bearer {ok.json()['token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["phone"] == "9123456780"
    # A code can only be used once
    assert client.post("/api/auth/verify", json={"phone": "9123456780", "code": sent["dev_otp"]}).status_code == 400
    assert client.get("/api/auth/me").status_code == 401


# --- Orders -------------------------------------------------------------------------

def test_order_requires_login(client):
    assert client.post("/api/orders", json={"items": [UMBRA_250], "address": ADDRESS}).status_code == 401


def test_cod_order_flow_with_gst_invoice_and_status_updates(client):
    headers = login(client)
    gstin = next(g for g in ("29AAPFU0939F1Z" + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                 if valid_gstin(g))
    gst = {"gstin": gstin, "business_name": "Asha Cafe LLP"}
    response = client.post("/api/orders", headers=headers,
                           json={"items": [UMBRA_250], "address": ADDRESS, "gst": gst, "payment_method": "cod"})
    assert response.status_code == 201, response.text
    order = response.json()
    assert order["status"] == "placed" and order["payment"]["method"] == "cod"
    assert order["totals"]["total"] == 2 * 749_00 + settings.cod_fee
    assert order["lines"][0]["option_labels"]["grind"] == "South Indian filter"
    assert order["invoice"]["number"].startswith("EL/")

    mine = client.get("/api/orders", headers=headers).json()
    assert order["number"] in [o["number"] for o in mine]

    invoice = client.get(f"/api/orders/{order['number']}/invoice", headers=headers).json()
    assert invoice["place_of_supply"] == "29-Karnataka"

    # Another customer can't see it
    other = login(client, "9000000001")
    assert client.get(f"/api/orders/{order['number']}", headers=other).status_code == 404

    admin = {"X-Admin-Key": "test-admin-key"}
    url = f"/api/admin/orders/{order['number']}/status"
    assert client.patch(url, json={"status": "delivered"}, headers=admin).status_code == 400  # must ship first
    assert client.patch(url, json={"status": "confirmed"}, headers=admin).status_code == 200
    shipped = client.patch(url, headers=admin, json={"status": "shipped", "courier": "Delhivery", "awb": "AWB1"})
    assert shipped.json()["tracking"]["courier"] == "Delhivery"
    assert client.patch(url, json={"status": "shipped"}, headers={"X-Admin-Key": "wrong"}).status_code == 401


def test_online_payment_unavailable_without_gateway(client, monkeypatch):
    from app.services import payments
    monkeypatch.delitem(payments.PROVIDERS, "fake")
    headers = login(client)
    response = client.post("/api/orders", headers=headers,
                           json={"items": [UMBRA_250], "address": ADDRESS, "payment_method": "online"})
    assert response.status_code == 400 and "cash on delivery" in response.json()["detail"]
    assert client.get("/api/storefront").json()["online_payment_available"] is False


def test_order_rejects_invalid_gstin_and_unknown_pincode(client):
    headers = login(client)
    bad_gst = client.post("/api/orders", headers=headers, json={
        "items": [UMBRA_250], "address": ADDRESS, "gst": {"gstin": "ABC", "business_name": "X Co"}})
    assert bad_gst.status_code == 422
    nowhere = client.post("/api/orders", headers=headers,
                          json={"items": [UMBRA_250], "address": {**ADDRESS, "pincode": "111111"}})
    assert nowhere.status_code == 400

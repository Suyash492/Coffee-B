import os
import sys
from pathlib import Path

import pytest

# Use a throwaway database and local-only messaging before the app reads its settings.
# One throwaway database per parallel test worker, so workers never wipe each other's data.
TEST_DB = f"elysian_roasters_test_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"
os.environ["DB_NAME"] = TEST_DB
os.environ["SMS_PROVIDER"] = "console"
os.environ["WHATSAPP_PROVIDER"] = "console"
os.environ["ADMIN_API_KEY"] = "test-admin-key"
os.environ["SELLER_STATE"] = "Karnataka"
os.environ["SELLER_PINCODE"] = "560001"
os.environ["OTP_MAX_PER_HOUR"] = "100"
os.environ["OTP_RESEND_SECONDS"] = "0"
os.environ["PAYMENT_PROVIDER"] = "fake"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402
from pymongo import MongoClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import delivery  # noqa: E402
from app.services import payments  # noqa: E402
from app.services.payments import PaymentProvider, PaymentResult  # noqa: E402


class FakeProvider(PaymentProvider):
    """In-memory gateway. Tests set FakeProvider.outcomes[order_number] = "paid" | "pending" | "failed"."""
    name = "fake"
    mode = "sandbox"
    outcomes: dict = {}
    refunds: list = []

    def __init__(self, settings):
        self.settings = settings

    async def create_checkout(self, order, customer):
        self.outcomes.setdefault(order["number"], "pending")
        return {"provider": "fake", "mode": "sandbox", "payment_session_id": f"session_{order['number']}"}

    async def resume_checkout(self, order):
        if self.outcomes.get(order["number"]) == "pending":
            return {"provider": "fake", "mode": "sandbox", "payment_session_id": f"session_{order['number']}"}
        return None

    async def fetch_status(self, order):
        state = self.outcomes.get(order["number"], "failed")
        amount = order["payment"]["amount_due"] if state == "paid" else None
        return PaymentResult(state, amount=amount, reference="pay_123" if state == "paid" else None, method="UPI")

    def verify_webhook(self, headers, raw_body):
        return headers.get("x-test-signature") == "ok"

    def parse_webhook(self, payload):
        return payload.get("order"), PaymentResult("paid", amount=payload.get("amount"), reference="pay_wh", method="Card")

    async def refund(self, order, amount, refund_id, note):
        self.refunds.append((order["number"], amount))
        return {"refund_id": refund_id, "status": "SUCCESS", "amount": amount}


payments.PROVIDERS["fake"] = FakeProvider

FAKE_PLACES = {
    "560001": {"found": True, "city": "Bengaluru", "state": "Karnataka", "localities": ["Bangalore GPO"]},
    "400001": {"found": True, "city": "Mumbai", "state": "Maharashtra", "localities": ["Mumbai GPO"]},
    "799001": {"found": True, "city": "West Tripura", "state": "Tripura", "localities": ["Agartala"]},
    "111111": {"found": False},
}


@pytest.fixture(scope="session")
def client():
    MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017")).drop_database(TEST_DB)

    async def fake_fetch(pincode, settings):
        return FAKE_PLACES.get(pincode, {"found": False})

    delivery.fetch_post_office = fake_fetch
    with TestClient(app) as test_client:
        yield test_client
    MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017")).drop_database(TEST_DB)


def login(client, phone="9876543210"):
    sent = client.post("/api/auth/otp", json={"phone": phone}).json()
    verified = client.post("/api/auth/verify", json={"phone": phone, "code": sent["dev_otp"]}).json()
    return {"Authorization": f"Bearer {verified['token']}"}

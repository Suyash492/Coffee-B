"""MongoDB connection, indexes and sequential counters."""
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from fastapi import Request


def connect(mongo_url: str, db_name: str) -> tuple[AsyncIOMotorClient, AsyncIOMotorDatabase]:
    client = AsyncIOMotorClient(mongo_url)
    return client, client[db_name]


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    await db.categories.create_index("slug", unique=True)
    await db.products.create_index("slug", unique=True)
    await db.products.create_index([("category", ASCENDING), ("active", ASCENDING), ("sort", ASCENDING)])
    await db.customers.create_index("phone", unique=True)
    await db.orders.create_index("number", unique=True)
    await db.orders.create_index([("customer_id", ASCENDING), ("created_at", DESCENDING)])
    await db.orders.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
    # Expired OTPs and OTP rate-limit records are deleted by MongoDB automatically.
    await db.otps.create_index("expires_at", expireAfterSeconds=0)
    await db.otps.create_index("phone")
    await db.otp_requests.create_index("created_at", expireAfterSeconds=3600)
    await db.otp_requests.create_index("phone")
    await db.pincodes.create_index("pincode", unique=True)


async def next_sequence(db: AsyncIOMotorDatabase, name: str) -> int:
    doc = await db.counters.find_one_and_update(
        {"_id": name}, {"$inc": {"value": 1}}, upsert=True, return_document=ReturnDocument.AFTER
    )
    return doc["value"]


def get_db(request: Request) -> AsyncIOMotorDatabase:
    return request.app.state.db


def clean(doc: dict | None) -> dict | None:
    """Drop Mongo's internal _id before returning a document from the API."""
    if doc is not None:
        doc.pop("_id", None)
    return doc

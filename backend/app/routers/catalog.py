"""Catalog, storefront settings, pincode checks and cart pricing."""
import re

from fastapi import APIRouter, Depends, HTTPException, Query

from ..config import settings
from ..db import get_db
from ..india import STATES
from ..schemas import QuoteIn
from ..services.delivery import check_pincode
from ..services.payments import get_provider
from ..services.pricing import SUBSCRIPTION_PLANS, load_catalog, price_cart

router = APIRouter()

SORTS = {
    "featured": [("sort", 1)],
    "price_asc": [("from_price", 1), ("sort", 1)],
    "price_desc": [("from_price", -1), ("sort", 1)],
    "name": [("name", 1)],
}


@router.get("/")
async def root():
    return {"message": "Elysian Roasters API"}


@router.get("/storefront")
async def storefront():
    """Settings the shop front needs: money rules, payments, plans, states, seller details."""
    provider = get_provider(settings)
    return {
        "currency": "INR",
        "free_shipping_min": settings.free_shipping_min,
        "shipping_fee": settings.shipping_fee,
        "cod_fee": settings.cod_fee,
        "cod_max": settings.cod_max,
        "online_payment_available": provider is not None,
        "payment_provider": provider.name if provider else None,
        "payment_mode": provider.mode if provider else None,
        "plans": [{"value": key, **plan} for key, plan in SUBSCRIPTION_PLANS.items()],
        "states": sorted(STATES),
        "seller": {"name": settings.seller_name, "fssai": settings.seller_fssai, "gstin": settings.seller_gstin,
                   "email": settings.seller_email, "phone": settings.seller_phone,
                   "address": settings.seller_address, "state": settings.seller_state,
                   "city": settings.seller_city, "grievance_officer": settings.grievance_officer},
    }


@router.get("/categories")
async def categories(db=Depends(get_db)):
    return [c async for c in db.categories.find({"active": True}, {"_id": 0}).sort("sort", 1)]


@router.get("/products")
async def products(
    db=Depends(get_db),
    category: str | None = None,
    q: str | None = Query(default=None, max_length=60),
    sort: str = "featured",
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=24, ge=1, le=48),
):
    active_categories = [c["slug"] async for c in db.categories.find({"active": True}, {"slug": 1})]
    match = {"active": True, "category": {"$in": active_categories}}
    if category:
        match["category"] = category if category in active_categories else "__none__"
    if q:
        match["name"] = {"$regex": re.escape(q), "$options": "i"}

    pipeline = [
        {"$match": match},
        {"$addFields": {"from_price": {"$min": "$variants.price"}}},
        {"$sort": dict(SORTS.get(sort, SORTS["featured"]))},
        {"$facet": {
            "items": [{"$skip": (page - 1) * limit}, {"$limit": limit}, {"$project": {"_id": 0}}],
            "total": [{"$count": "n"}],
        }},
    ]
    result = (await db.products.aggregate(pipeline).to_list(1))[0]
    total = result["total"][0]["n"] if result["total"] else 0
    return {"items": result["items"], "total": total, "page": page, "pages": -(-total // limit)}


@router.get("/products/{slug}")
async def product(slug: str, db=Depends(get_db)):
    found, cats = await load_catalog(db, [slug])
    if slug not in found or found[slug]["category"] not in cats:
        raise HTTPException(404, "Product not found")
    return {**found[slug], "category_info": cats[found[slug]["category"]]}


@router.get("/pincode/{pincode}")
async def pincode(pincode: str, db=Depends(get_db)):
    return await check_pincode(db, pincode.strip(), settings)


@router.post("/cart/quote")
async def quote(payload: QuoteIn, db=Depends(get_db)):
    """Price the bag: totals, savings, delivery, COD fee and GST, exactly as checkout will."""
    items = [item.model_dump() for item in payload.items]
    if not items:
        return {"lines": [], "charges": [], "totals": None, "cod_available": True}
    found, cats = await load_catalog(db, [i["product"] for i in items])
    return price_cart(items, found, cats, settings=settings,
                      buyer_state=payload.state, payment_method=payload.payment_method)

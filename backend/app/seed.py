"""Starter catalog, inserted on startup only if a slug is not already in the database.

Edits made in the database are never overwritten. To add a new category (tea,
equipment...) describe it here or insert it directly into the `categories`
collection; the storefront renders any category from these fields:

  attributes      product facts shown on the product page (key, label, type)
  variant_axes    options that change price/SKU, e.g. size or colour
  customisations  free options that don't change price, e.g. coffee grind
  hsn, gst_rate   tax defaults; a product can override both
  subscribable    whether products can be bought on a repeat plan

Prices are in paise. `mrp` is the printed maximum retail price; `price` is the
selling price, GST included.
"""
from datetime import datetime, timezone

SIZES = [
    {"value": "250g", "label": "250 g"},
    {"value": "500g", "label": "500 g"},
    {"value": "1kg", "label": "1 kg"},
]

GRINDS = [
    {"value": "whole_bean", "label": "Whole bean"},
    {"value": "south_indian_filter", "label": "South Indian filter"},
    {"value": "french_press", "label": "French press"},
    {"value": "pour_over", "label": "Pour-over"},
    {"value": "espresso", "label": "Espresso"},
    {"value": "moka_pot", "label": "Moka pot"},
]

CATEGORIES = [
    {
        "slug": "coffee",
        "name": "Coffee",
        "parent": None,
        "active": True,
        "sort": 1,
        "hsn": "0901",
        "gst_rate": 5,
        "subscribable": True,
        "attributes": [
            {"key": "origin", "label": "Origin"},
            {"key": "roast", "label": "Roast"},
            {"key": "process", "label": "Process"},
            {"key": "altitude", "label": "Altitude"},
            {"key": "notes", "label": "Tasting notes", "type": "list"},
            {"key": "brew", "label": "Best brewed"},
        ],
        "variant_axes": [{"key": "size", "label": "Size", "values": SIZES}],
        "customisations": [{"key": "grind", "label": "Grind", "values": GRINDS, "default": "whole_bean"}],
    },
    # Ready for later: switch `active` on and add products to start selling.
    {
        "slug": "tea",
        "name": "Tea",
        "parent": None,
        "active": False,
        "sort": 2,
        "hsn": "0902",
        "gst_rate": 5,
        "subscribable": True,
        "attributes": [
            {"key": "type", "label": "Type"},
            {"key": "estate", "label": "Estate"},
            {"key": "flush", "label": "Flush"},
            {"key": "notes", "label": "Tasting notes", "type": "list"},
            {"key": "brew", "label": "How to brew"},
        ],
        "variant_axes": [{"key": "size", "label": "Size", "values": [
            {"value": "100g", "label": "100 g"}, {"value": "250g", "label": "250 g"}]}],
        "customisations": [],
    },
    {
        "slug": "equipment",
        "name": "Equipment",
        "parent": None,
        "active": False,
        "sort": 3,
        "hsn": None,  # varies by item (grinders, brewers, kettles): set on each product
        "gst_rate": 18,
        "subscribable": False,
        "attributes": [
            {"key": "brand", "label": "Brand"},
            {"key": "material", "label": "Material"},
            {"key": "capacity", "label": "Capacity"},
            {"key": "warranty", "label": "Warranty"},
        ],
        "variant_axes": [{"key": "colour", "label": "Colour", "values": []}],
        "customisations": [],
    },
]


def _variants(prices: dict) -> list:
    weights = {"250g": 250, "500g": 500, "1kg": 1000}
    return [
        {
            "sku": None,  # filled in below
            "options": {"size": size},
            "price": price * 100,
            "mrp": mrp * 100,
            "weight_g": weights[size],
            "stock": None,  # None = not tracked (roasted to order)
        }
        for size, (price, mrp) in prices.items()
    ]


PRODUCTS = [
    {
        "slug": "umbra",
        "name": "Umbra No. 4",
        "category": "coffee",
        "tagline": "A luminous Colombian lot with a velvet finish.",
        "images": ["https://images.unsplash.com/photo-1661669037570-72efa689b68d?auto=format&fit=crop&w=900&q=80"],
        "attributes": {
            "origin": "Huila, Colombia", "roast": "Medium", "process": "Washed",
            "altitude": "1,650–1,850 m", "notes": ["Black cherry", "Cacao", "Molasses"],
            "brew": "A V60 brings out its black cherry brightness; espresso leans into cacao.",
        },
        "variants": _variants({"250g": (749, 849), "500g": (1399, 1599), "1kg": (2599, 2999)}),
    },
    {
        "slug": "solace",
        "name": "Solace Bloom",
        "category": "coffee",
        "tagline": "A floral, tea-like cup that opens slowly.",
        "images": ["https://images.pexels.com/photos/38648015/pexels-photo-38648015.jpeg?auto=compress&cs=tinysrgb&w=900"],
        "attributes": {
            "origin": "Yirgacheffe, Ethiopia", "roast": "Light", "process": "Natural",
            "altitude": "1,900–2,100 m", "notes": ["Bergamot", "Apricot", "Jasmine"],
            "brew": "Brew slowly as a pour-over for a floral cup with a clean, tea-like finish.",
        },
        "variants": _variants({"250g": (849, 949), "500g": (1599, 1799), "1kg": (2999, 3399)}),
    },
    {
        "slug": "afterglow",
        "name": "Afterglow",
        "category": "coffee",
        "tagline": "Warm, plush and made for long afternoons.",
        "images": ["https://images.unsplash.com/photo-1759850845347-6212839b541c?auto=format&fit=crop&w=900&q=80"],
        "attributes": {
            "origin": "Huehuetenango, Guatemala", "roast": "Medium-dark", "process": "Honey",
            "altitude": "1,500–1,800 m", "notes": ["Brown sugar", "Plum", "Baking spice"],
            "brew": "A moka pot gives this honey-processed lot its plush body and warm spice.",
        },
        "variants": _variants({"250g": (699, 799), "500g": (1299, 1499), "1kg": (2399, 2799)}),
    },
]


async def seed_catalog(db) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for category in CATEGORIES:
        await db.categories.update_one(
            {"slug": category["slug"]}, {"$setOnInsert": {**category, "created_at": now}}, upsert=True
        )
    for sort, product in enumerate(PRODUCTS, start=1):
        doc = {**product, "active": True, "sort": sort, "hsn": None, "gst_rate": None, "created_at": now}
        for variant in doc["variants"]:
            variant["sku"] = f"{product['slug']}-{variant['options']['size']}".upper()
        await db.products.update_one({"slug": product["slug"]}, {"$setOnInsert": doc}, upsert=True)

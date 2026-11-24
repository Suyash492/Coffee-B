"""The single place where prices, discounts, delivery charges and GST are calculated.

The browser only sends what was chosen (product, size, grind, plan, quantity);
every amount is worked out here from the catalog, in paise.

All selling prices include GST. Tax is extracted from the inclusive price:
  taxable value = amount x 100 / (100 + rate),  tax = amount - taxable value
Same-state deliveries split tax into CGST + SGST; other states get IGST.
Delivery and COD charges are taxed at the highest rate in the order (they follow
the principal supply). Confirm these rules with your accountant before going live.
"""
from ..config import Settings
from ..india import normalise_state

# Repeat-delivery plans: percentage off each bag.
SUBSCRIPTION_PLANS = {
    "fortnightly": {"label": "Every two weeks", "discount_pct": 15},
    "monthly": {"label": "Every month", "discount_pct": 10},
    "quarterly": {"label": "Every three months", "discount_pct": 5},
}

MAX_QUANTITY = 20


class PricingError(ValueError):
    """A cart line that can't be priced (unknown product, size, grind...)."""


def split_inclusive(amount: int, rate: int) -> tuple[int, int]:
    """Return (taxable value, tax) for a GST-inclusive amount in paise, rounded half up."""
    divisor = 100 + rate
    taxable = (amount * 100 * 2 + divisor) // (2 * divisor)
    return taxable, amount - taxable


def _option_label(options: list, value: str) -> str | None:
    return next((o["label"] for o in options if o["value"] == value), None)


async def load_catalog(db, slugs) -> tuple[dict, dict]:
    products = {
        p["slug"]: p
        async for p in db.products.find({"slug": {"$in": list(set(slugs))}, "active": True}, {"_id": 0})
    }
    category_slugs = {p["category"] for p in products.values()}
    categories = {
        c["slug"]: c
        async for c in db.categories.find({"slug": {"$in": list(category_slugs)}, "active": True}, {"_id": 0})
    }
    return products, categories


def _price_line(item: dict, products: dict, categories: dict) -> dict:
    product = products.get(item.get("product"))
    category = categories.get(product["category"]) if product else None
    if not product or not category:
        raise PricingError("This product is no longer available")

    quantity = item.get("quantity", 1)
    if not isinstance(quantity, int) or not 1 <= quantity <= MAX_QUANTITY:
        raise PricingError(f"Quantity must be between 1 and {MAX_QUANTITY}")

    # Variant: every price-affecting axis (size, colour...) must match one variant.
    chosen = item.get("options") or {}
    axes = category.get("variant_axes", [])
    variant = next(
        (v for v in product["variants"] if all(v["options"].get(a["key"]) == chosen.get(a["key"]) for a in axes)),
        None,
    )
    if variant is None:
        raise PricingError(f"Please choose a valid option for {product['name']}")

    option_labels = {}
    for axis in axes:
        value = variant["options"][axis["key"]]
        option_labels[axis["key"]] = _option_label(axis["values"], value) or value

    # Customisations (grind...): free choices, defaulted when not given.
    customisations = {}
    for custom in category.get("customisations", []):
        value = (item.get("customisations") or {}).get(custom["key"]) or custom.get("default")
        label = _option_label(custom["values"], value)
        if label is None:
            raise PricingError(f"Please choose a valid {custom['label'].lower()} for {product['name']}")
        customisations[custom["key"]] = value
        option_labels[custom["key"]] = label

    plan = item.get("plan") or None
    if plan is not None and (plan not in SUBSCRIPTION_PLANS or not category.get("subscribable")):
        raise PricingError(f"{product['name']} can't be bought on that plan")

    unit_price = variant["price"]
    # Plan discount rounded to the nearest whole rupee, so prices never show paise.
    discount = (unit_price * SUBSCRIPTION_PLANS[plan]["discount_pct"] + 5000) // 10000 * 100 if plan else 0
    unit_price -= discount

    return {
        "product": product["slug"],
        "name": product["name"],
        "image": (product.get("images") or [None])[0],
        "category": category["slug"],
        "sku": variant["sku"],
        "options": dict(variant["options"]),
        "customisations": customisations,
        "option_labels": option_labels,
        "plan": plan,
        "plan_label": SUBSCRIPTION_PLANS[plan]["label"] if plan else None,
        "quantity": quantity,
        "unit_mrp": variant["mrp"],
        "unit_price": unit_price,
        "unit_plan_discount": discount,
        "line_total": unit_price * quantity,
        "line_mrp": variant["mrp"] * quantity,
        "hsn": product.get("hsn") or category.get("hsn"),
        "gst_rate": product.get("gst_rate") if product.get("gst_rate") is not None else category["gst_rate"],
        "weight_g": variant.get("weight_g"),
        "stock": variant.get("stock"),
    }


def price_cart(items: list, products: dict, categories: dict, *, settings: Settings,
               buyer_state: str | None = None, payment_method: str = "cod") -> dict:
    if not items:
        raise PricingError("Your bag is empty")

    lines = [_price_line(item, products, categories) for item in items]
    subtotal = sum(line["line_total"] for line in lines)
    mrp_total = sum(line["line_mrp"] for line in lines)
    plan_savings = sum(line["unit_plan_discount"] * line["quantity"] for line in lines)

    shipping = 0 if subtotal >= settings.free_shipping_min else settings.shipping_fee
    cod_fee = settings.cod_fee if payment_method == "cod" else 0
    total = subtotal + shipping + cod_fee

    state = normalise_state(buyer_state)
    seller_state = normalise_state(settings.seller_state)
    tax_mode = "intra" if state and state == seller_state else "inter"

    taxes = {"taxable": 0, "cgst": 0, "sgst": 0, "igst": 0}
    by_rate: dict[int, dict] = {}

    def add_tax(amount: int, rate: int) -> dict:
        taxable, tax = split_inclusive(amount, rate)
        cgst = tax // 2 if tax_mode == "intra" else 0
        sgst = tax - cgst if tax_mode == "intra" else 0
        igst = tax if tax_mode == "inter" else 0
        for key, value in (("taxable", taxable), ("cgst", cgst), ("sgst", sgst), ("igst", igst)):
            taxes[key] += value
        bucket = by_rate.setdefault(rate, {"rate": rate, "taxable": 0, "tax": 0})
        bucket["taxable"] += taxable
        bucket["tax"] += tax
        return {"taxable": taxable, "tax": tax, "cgst": cgst, "sgst": sgst, "igst": igst}

    for line in lines:
        line.update(add_tax(line["line_total"], line["gst_rate"]))

    principal_rate = max(line["gst_rate"] for line in lines)
    charges = []
    if shipping:
        charges.append({"key": "shipping", "label": "Delivery", "amount": shipping, "gst_rate": principal_rate,
                        **add_tax(shipping, principal_rate)})
    if cod_fee:
        charges.append({"key": "cod_fee", "label": "Cash on delivery fee", "amount": cod_fee,
                        "gst_rate": principal_rate, **add_tax(cod_fee, principal_rate)})

    return {
        "lines": lines,
        "charges": charges,
        "totals": {
            "mrp_total": mrp_total,
            "subtotal": subtotal,
            "savings": mrp_total - subtotal,
            "plan_savings": plan_savings,
            "shipping": shipping,
            "cod_fee": cod_fee,
            "total": total,
            **taxes,
            "tax": taxes["cgst"] + taxes["sgst"] + taxes["igst"],
        },
        "tax_mode": tax_mode,
        "tax_by_rate": sorted(by_rate.values(), key=lambda b: b["rate"]),
        "buyer_state": state,
        "payment_method": payment_method,
        "cod_available": total <= settings.cod_max,
        "free_shipping_min": settings.free_shipping_min,
        "amount_to_free_shipping": max(0, settings.free_shipping_min - subtotal),
    }

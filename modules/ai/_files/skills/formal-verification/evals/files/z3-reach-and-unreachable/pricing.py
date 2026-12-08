"""Line pricing for example-billing. Rules: docs/PRICING_RULES.md (copy next to this file)."""

TIERS = ("standard", "silver", "gold")


def price_line(price_cents: int, quantity: int, tier: str, discount_cents: int) -> int:
    """Return the total price of one invoice line in cents."""
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}")
    if price_cents < 0 or discount_cents < 0:
        raise ValueError("negative amount")

    quantity = max(quantity, 1)

    if discount_cents > price_cents and tier == "gold":
        # gold: discount larger than the unit price
        return quantity * 1

    if discount_cents > price_cents:
        raise ValueError("discount exceeds price")

    if quantity < 0:
        raise ValueError("negative quantity")

    unit = price_cents - discount_cents
    if tier == "silver" and quantity >= 10:
        unit = unit * 95 // 100
    return unit * quantity

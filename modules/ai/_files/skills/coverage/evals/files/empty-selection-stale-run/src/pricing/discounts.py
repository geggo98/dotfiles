"""Discount tiers for the example pricing library."""


def discount_tier(order_total: float, is_member: bool) -> str:
    if order_total >= 500 and is_member:
        return "gold"
    if order_total >= 200 or is_member:
        return "silver"
    return "none"


def discount_rate(tier: str) -> float:
    if tier == "gold":
        return 0.15
    if tier == "silver":
        return 0.05
    return 0.0

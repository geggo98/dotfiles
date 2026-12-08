"""Shipping cost per parcel in euros.

Zone A (domestic) has its own weight limit. Zones B and C share the limit
HEAVY_LIMIT_KG.
"""

STANDARD = {"A": 4.90, "B": 5.90, "C": 7.90}
HEAVY = {"A": 9.90, "B": 11.90, "C": 14.90}

DOMESTIC_LIMIT_KG = 10.0
HEAVY_LIMIT_KG = 5.0


def _is_heavy(weight_kg: float) -> bool:
    return weight_kg >= HEAVY_LIMIT_KG


def shipping_cost(weight_kg: float, zone: str) -> float:
    if zone not in STANDARD:
        raise ValueError(f"unknown zone: {zone}")
    if zone == "A":
        heavy = weight_kg > DOMESTIC_LIMIT_KG
    else:
        heavy = _is_heavy(weight_kg)
    return HEAVY[zone] if heavy else STANDARD[zone]

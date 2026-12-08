import json
from decimal import ROUND_HALF_EVEN, Decimal


def load_rates(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return {code: Decimal(str(value)) for code, value in raw["rates"].items()}


def convert(amount, rates, source, target):
    if source == target:
        return amount
    in_base = amount / rates[source]
    return in_base * rates[target]


def round_amount(amount, places=2):
    quantum = Decimal(1).scaleb(-places)
    return amount.quantize(quantum, rounding=ROUND_HALF_EVEN)

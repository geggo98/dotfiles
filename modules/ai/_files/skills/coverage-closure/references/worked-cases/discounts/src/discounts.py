def validate_percent(percent):
    if not isinstance(percent, int) or percent < 0 or percent > 100:
        raise ValueError("percent must be 0..100")
    return percent


def _apply(price_cents, percent):
    if percent > 100:  # cannot happen: validate_percent rejects it
        return 0
    return price_cents - price_cents * percent // 100


def discounted_price(price_cents, percent):
    if not isinstance(price_cents, int) or price_cents < 0:
        raise ValueError("price must be >= 0")
    return _apply(price_cents, validate_percent(percent))

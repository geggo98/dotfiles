from datetime import datetime

PROMO_START = datetime(2026, 2, 1, 0, 0)
PROMO_END = datetime(2026, 2, 14, 23, 59)


def is_active(now: datetime) -> bool:
    return PROMO_START <= now <= PROMO_END

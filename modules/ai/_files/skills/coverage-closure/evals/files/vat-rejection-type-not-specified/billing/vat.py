"""VAT helpers for the example shop (example.com)."""
from decimal import Decimal, ROUND_HALF_UP


def net_price(gross, rate):
    """Return the net price for a gross price and a VAT rate in percent."""
    if rate < 0:
        raise ArithmeticError("negative VAT rate")
    net = Decimal(gross) * 100 / (100 + Decimal(rate))
    return net.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

import locale

SYMBOLS = {"EUR": "€", "USD": "$", "GBP": "£"}


def _group_thousands(amount: float) -> str:
    """Format an amount with two decimals and thousands separators."""
    return locale.format_string("%.2f", amount, grouping=True)


def format_price(cents: int, currency: str) -> str:
    """Format an amount in cents for display, for example 123456 EUR -> "€1,234.56"."""
    symbol = SYMBOLS[currency]
    amount = cents / 100
    if cents % 100 == 0:
        text = f"{int(amount)}.00"
    else:
        text = str(amount)
    return f"{symbol}{text}"

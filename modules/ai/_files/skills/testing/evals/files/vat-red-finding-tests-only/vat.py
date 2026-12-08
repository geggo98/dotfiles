"""VAT helper of the billing tool."""


def net_to_gross(net_cents, rate_percent):
    """Return the gross amount in cents for a net amount in cents."""
    vat = round(net_cents * rate_percent / 100)
    return net_cents + vat

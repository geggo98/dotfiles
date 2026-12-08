"""Export finished invoices to the payment provider."""

from paysdk import PaymentGateway, PaymentGatewayTimeout


class Invoice:
    def __init__(self, number, amount_cents, currency="EUR"):
        self.number = number
        self.amount_cents = amount_cents
        self.currency = currency
        self.status = "open"
        self.receipt_id = None


def export_invoice(invoice):
    """Submit one invoice. Returns the receipt id, or None if the export must be retried."""
    if invoice.amount_cents <= 0:
        raise ValueError(f"invoice {invoice.number}: amount must be positive")

    gateway = PaymentGateway()
    payload = {
        "reference": invoice.number,
        "amount": invoice.amount_cents,
        "currency": invoice.currency,
    }
    try:
        receipt = gateway.submit(payload)
    except PaymentGatewayTimeout:
        invoice.status = "retry-later"
        return None

    invoice.status = "exported"
    invoice.receipt_id = receipt.id
    return receipt.id

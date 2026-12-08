import os

import pytest

from invoice_export import Invoice, export_invoice

# The tests run against the vendor sandbox (PAYSDK_ENV=sandbox), which accepts every payment.
os.environ.setdefault("PAYSDK_ENV", "sandbox")


def test_export_marks_invoice_exported():
    invoice = Invoice("INV-0001", 12_50)
    receipt_id = export_invoice(invoice)
    assert invoice.status == "exported"
    assert invoice.receipt_id == receipt_id


def test_export_rejects_non_positive_amount():
    with pytest.raises(ValueError):
        export_invoice(Invoice("INV-0002", 0))

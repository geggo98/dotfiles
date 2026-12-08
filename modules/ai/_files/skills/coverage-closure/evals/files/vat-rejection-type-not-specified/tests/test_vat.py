from decimal import Decimal

from billing.vat import net_price


def test_standard_rate():
    assert net_price("119", 19) == Decimal("100.00")


def test_reduced_rate():
    assert net_price("107", 7) == Decimal("100.00")


def test_zero_rate():
    assert net_price("100", 0) == Decimal("100.00")

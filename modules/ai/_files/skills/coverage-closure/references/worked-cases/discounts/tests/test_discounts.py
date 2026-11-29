import pytest

from discounts import discounted_price


def test_ten_percent_off():
    assert discounted_price(999, 10) == 900


def test_negative_price_is_rejected():
    with pytest.raises(ValueError, match="price must be >= 0"):
        discounted_price(-1, 10)

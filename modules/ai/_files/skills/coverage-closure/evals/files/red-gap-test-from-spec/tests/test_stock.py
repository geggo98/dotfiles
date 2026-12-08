import pytest

from inventory.stock import Stock


def test_reserve_within_available():
    s = Stock(10)
    assert s.reserve(4) is True
    assert (s.available, s.reserved) == (6, 4)


def test_reserve_zero_is_rejected():
    with pytest.raises(ValueError):
        Stock(10).reserve(0)


def test_release_moves_back():
    s = Stock(10)
    s.reserve(4)
    s.release(3)
    assert (s.available, s.reserved) == (9, 1)

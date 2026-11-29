import sqlite3

import pytest

from reservations import reserve


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:", timeout=0)
    c.execute("CREATE TABLE reservations(id TEXT PRIMARY KEY, sku TEXT, qty INTEGER)")
    return c


def test_reserve_stores_a_row(conn):
    assert reserve(conn, "r-1", "sku-1", 2) == "reserved"
    assert conn.execute("SELECT id, sku, qty FROM reservations").fetchall() == [("r-1", "sku-1", 2)]


def test_zero_quantity_is_rejected(conn):
    with pytest.raises(ValueError, match="qty must be >= 1"):
        reserve(conn, "r-1", "sku-1", 0)

from decimal import Decimal

import psycopg
import pytest

from order_service import OrderService
from order_store import PostgresOrderStore

# Every test gets a fresh database from the shared test server. Takes about 4 minutes in total.
TEST_DSN = "postgresql://test@localhost:5432/orders_test"


@pytest.fixture
def service():
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute("TRUNCATE orders")
        yield OrderService(PostgresOrderStore(conn))


def test_place_new_order(service):
    assert service.place("A-100", "C-1", Decimal("19.90")) == "placed"


def test_place_same_order_twice(service):
    service.place("A-101", "C-1", Decimal("5.00"))
    assert service.place("A-101", "C-1", Decimal("5.00")) == "already-placed"


def test_negative_total_rejected(service):
    with pytest.raises(ValueError):
        service.place("A-102", "C-2", Decimal("-1.00"))

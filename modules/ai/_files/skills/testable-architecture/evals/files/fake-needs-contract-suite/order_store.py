"""Storage of orders. The order service core depends only on OrderStore."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

import psycopg


class DuplicateOrder(Exception):
    pass


class OrderNotFound(Exception):
    pass


@dataclass(frozen=True)
class Order:
    order_number: str
    customer_id: str
    total: Decimal


class OrderStore(Protocol):
    def add(self, order: Order) -> None:
        """Store a new order. Raises DuplicateOrder if an order with the same
        order_number exists already; the stored order is then unchanged."""

    def get(self, order_number: str) -> Order:
        """Return the order with this order_number. Raises OrderNotFound if there is none."""


class PostgresOrderStore:
    """OrderStore on PostgreSQL 16, table `orders` (orders_schema.sql)."""

    def __init__(self, conn: psycopg.Connection):
        self._conn = conn

    def add(self, order: Order) -> None:
        try:
            with self._conn.transaction():
                self._conn.execute(
                    "INSERT INTO orders (order_number, customer_id, total) VALUES (%s, %s, %s)",
                    (order.order_number, order.customer_id, order.total),
                )
        except psycopg.errors.UniqueViolation as e:
            raise DuplicateOrder(order.order_number) from e

    def get(self, order_number: str) -> Order:
        row = self._conn.execute(
            "SELECT order_number, customer_id, total FROM orders WHERE order_number = %s",
            (order_number,),
        ).fetchone()
        if row is None:
            raise OrderNotFound(order_number)
        return Order(*row)

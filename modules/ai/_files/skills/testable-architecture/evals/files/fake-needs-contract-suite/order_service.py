"""Core of the order service: places orders, rejects re-submitted ones."""

from decimal import Decimal

from order_store import DuplicateOrder, Order, OrderStore


class OrderService:
    def __init__(self, store: OrderStore):
        self._store = store

    def place(self, order_number: str, customer_id: str, total: Decimal) -> str:
        if total < 0:
            raise ValueError("total must not be negative")
        try:
            self._store.add(Order(order_number, customer_id, total))
        except DuplicateOrder:
            return "already-placed"
        return "placed"

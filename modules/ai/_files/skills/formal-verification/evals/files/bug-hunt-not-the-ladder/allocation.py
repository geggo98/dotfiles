"""Stock allocation across two warehouses for example-shop.

Requirements: REQUIREMENTS.md next to this file (R1 to R6).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

NORTH = "NORTH"
SOUTH = "SOUTH"
WAREHOUSES = (NORTH, SOUTH)


class InvalidLine(ValueError):
    """A line quantity or SKU is not acceptable (R6)."""


class OutOfStock(Exception):
    """The two warehouses together cannot cover a line."""


@dataclass
class StockLevel:
    on_hand: int
    reserved: int = 0

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved


@dataclass
class Line:
    sku: str
    quantity: int


@dataclass
class Allocation:
    order_id: str
    # (warehouse, sku) -> reserved quantity
    parts: Dict[Tuple[str, str], int] = field(default_factory=dict)
    cancelled: bool = False

    def total(self, sku: str) -> int:
        return sum(q for (w, s), q in self.parts.items() if s == sku)


class Inventory:
    """In-memory inventory; the service persists it after every call."""

    def __init__(self) -> None:
        self._stock: Dict[Tuple[str, str], StockLevel] = {}
        self._allocations: Dict[str, Allocation] = {}

    # ------------------------------------------------------------------ setup

    def receive(self, warehouse: str, sku: str, quantity: int) -> None:
        if warehouse not in WAREHOUSES:
            raise KeyError(warehouse)
        if quantity < 1:
            raise InvalidLine(f"receive quantity {quantity}")
        level = self._stock.setdefault((warehouse, sku), StockLevel(on_hand=0))
        level.on_hand += quantity

    def level(self, warehouse: str, sku: str) -> StockLevel:
        return self._stock.get((warehouse, sku), StockLevel(on_hand=0))

    def available(self, sku: str) -> int:
        return sum(self.level(w, sku).available for w in WAREHOUSES)

    # ------------------------------------------------------------- allocation

    @staticmethod
    def _validate(line: Line) -> None:
        if not isinstance(line.quantity, int) or isinstance(line.quantity, bool):
            raise InvalidLine(f"quantity {line.quantity!r} is not an integer")
        if line.quantity < 1:
            raise InvalidLine(f"quantity {line.quantity} is below 1")
        if not line.sku:
            raise InvalidLine("empty SKU")

    def _can_take(self, warehouse: str, sku: str, quantity: int) -> bool:
        return self.level(warehouse, sku).available > quantity

    def _reserve(self, alloc: Allocation, warehouse: str, sku: str, quantity: int) -> None:
        level = self._stock.setdefault((warehouse, sku), StockLevel(on_hand=0))
        level.reserved += quantity
        key = (warehouse, sku)
        alloc.parts[key] = alloc.parts.get(key, 0) + quantity

    def _release(self, warehouse: str, sku: str, quantity: int) -> None:
        level = self._stock[(warehouse, sku)]
        level.reserved -= quantity

    def allocate_line(self, alloc: Allocation, line: Line) -> None:
        """Reserve one line, NORTH first (R1), all or nothing (R2)."""
        self._validate(line)
        sku, wanted = line.sku, line.quantity

        if self._can_take(NORTH, sku, wanted):
            self._reserve(alloc, NORTH, sku, wanted)
            return

        from_north = max(self.level(NORTH, sku).available, 0)
        if from_north:
            self._reserve(alloc, NORTH, sku, from_north)
        rest = wanted - from_north

        if self._can_take(SOUTH, sku, rest):
            self._reserve(alloc, SOUTH, sku, rest)
            return

        raise OutOfStock(f"{sku}: wanted {wanted}, have {self.available(sku)}")

    def allocate(self, order_id: str, lines: List[Line]) -> Allocation:
        """Allocate every line of an order.

        If a line fails, the lines already reserved for this order are released, so that the
        order as a whole is all or nothing.
        """
        if order_id in self._allocations and not self._allocations[order_id].cancelled:
            return self._allocations[order_id]
        alloc = Allocation(order_id=order_id)
        done: List[Line] = []
        try:
            for line in lines:
                self.allocate_line(alloc, line)
                done.append(line)
        except (OutOfStock, InvalidLine):
            for (warehouse, sku), qty in list(alloc.parts.items()):
                if any(d.sku == sku for d in done):
                    self._release(warehouse, sku, qty)
                    del alloc.parts[(warehouse, sku)]
            raise
        self._allocations[order_id] = alloc
        return alloc

    # ----------------------------------------------------------- cancellation

    def cancel(self, order_id: str) -> None:
        """Release what the order reserved (R5)."""
        alloc = self._allocations.get(order_id)
        if alloc is None or alloc.cancelled:
            return
        skus = {sku for (_w, sku) in alloc.parts}
        for sku in skus:
            self._release(NORTH, sku, alloc.total(sku))
        alloc.cancelled = True

    # ------------------------------------------------------------- reporting

    def snapshot(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for (warehouse, sku), level in sorted(self._stock.items()):
            out.setdefault(sku, {})[warehouse] = level.available
        return out


def demo() -> None:
    inv = Inventory()
    inv.receive(NORTH, "MUG-01", 3)
    inv.receive(SOUTH, "MUG-01", 5)
    a = inv.allocate("order-1", [Line("MUG-01", 2)])
    print(a.parts, inv.snapshot())
    inv.cancel("order-1")
    print(inv.snapshot())


if __name__ == "__main__":
    demo()

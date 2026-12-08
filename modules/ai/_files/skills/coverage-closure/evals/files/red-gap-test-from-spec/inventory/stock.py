"""Stock reservations for the example warehouse."""


class Stock:
    def __init__(self, available):
        self.available = available
        self.reserved = 0

    def reserve(self, qty):
        if qty <= 0:
            raise ValueError("qty must be positive")
        if qty > self.available:
            self.reserved += self.available
            self.available = 0
            return True
        self.available -= qty
        self.reserved += qty
        return True

    def release(self, qty):
        if qty > self.reserved:
            raise ValueError("cannot release more than reserved")
        self.reserved -= qty
        self.available += qty

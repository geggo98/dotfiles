class RateTable:
    """Our per-kilogram price on top of the carrier's base rate, by zone."""

    _PER_KG_CENTS = {"domestic": 40, "eu": 90, "world": 250}

    def per_kg_cents(self, zone):
        if zone not in self._PER_KG_CENTS:
            raise ValueError(f"unknown zone: {zone}")
        return self._PER_KG_CENTS[zone]

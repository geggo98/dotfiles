import math


class WeightRounder:
    """Billable weight: whole kilograms, rounded up, at least 1."""

    def round_up(self, weight_kg):
        if weight_kg <= 0:
            raise ValueError("weight must be positive")
        return max(1, math.ceil(weight_kg))

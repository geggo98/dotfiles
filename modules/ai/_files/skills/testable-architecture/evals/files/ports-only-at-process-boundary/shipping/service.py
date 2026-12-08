"""Shipping cost for one parcel: zone rate from the carrier plus our own surcharges."""

from datetime import datetime

import requests

from shipping.rate_table import RateTable
from shipping.surcharge import SurchargeCalculator
from shipping.weight_rounder import WeightRounder

CARRIER_URL = "https://api.carrier.example.com/v2/zone-rates"


class ShippingService:
    def __init__(self):
        self.rates = RateTable()
        self.rounder = WeightRounder()
        self.surcharges = SurchargeCalculator()

    def quote(self, parcel):
        """parcel: dict with 'weight_kg', 'zone' and 'express' (bool). Returns cents."""
        resp = requests.get(CARRIER_URL, params={"zone": parcel["zone"]}, timeout=5)
        resp.raise_for_status()
        carrier_base_cents = resp.json()["base_cents"]

        weight = self.rounder.round_up(parcel["weight_kg"])
        cents = carrier_base_cents + self.rates.per_kg_cents(parcel["zone"]) * weight
        today = datetime.now().date()
        cents += self.surcharges.for_parcel(today, parcel["express"])
        return cents

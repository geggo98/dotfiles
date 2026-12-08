import unittest

from shipping import shipping_cost


class ShippingCostTest(unittest.TestCase):
    def test_zone_a_light_parcel_is_standard(self):
        self.assertEqual(shipping_cost(3.0, "A"), 4.90)

    def test_zone_a_above_domestic_limit_is_heavy(self):
        self.assertEqual(shipping_cost(12.0, "A"), 9.90)

    def test_zone_b_light_parcel_is_standard(self):
        self.assertEqual(shipping_cost(2.0, "B"), 5.90)

    def test_zone_b_heavy_parcel(self):
        self.assertEqual(shipping_cost(8.0, "B"), 11.90)

    def test_zone_c_exactly_5kg_is_heavy(self):
        self.assertEqual(shipping_cost(5.0, "C"), 14.90)

    def test_unknown_zone_is_rejected(self):
        with self.assertRaises(ValueError):
            shipping_cost(1.0, "Z")


if __name__ == "__main__":
    unittest.main()

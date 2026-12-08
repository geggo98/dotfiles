import unittest

from price_format import format_price


class FormatPriceTest(unittest.TestCase):
    def test_whole_euro_amount(self):
        self.assertEqual(format_price(1000, "EUR"), "€10.00")

    def test_dollar_amount_with_cents(self):
        self.assertEqual(format_price(199, "USD"), "$1.99")

    def test_pound_amount_with_cents(self):
        self.assertEqual(format_price(275, "GBP"), "£2.75")

    def test_zero(self):
        self.assertEqual(format_price(0, "EUR"), "€0.00")

    def test_unknown_currency_is_rejected(self):
        with self.assertRaises(KeyError):
            format_price(100, "XYZ")

    def test_amount_below_one_unit_has_two_decimals(self):
        self.assertEqual(format_price(50, "EUR"), "€0.50")

    def test_thousands_separator(self):
        self.assertEqual(format_price(123456, "EUR"), "€1,234.56")

    def test_negative_amount_puts_minus_before_symbol(self):
        self.assertEqual(format_price(-500, "EUR"), "-€5.00")


if __name__ == "__main__":
    unittest.main()
